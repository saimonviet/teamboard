"""Dependency Injection: dựng Repository -> Service/Facade/Proxy/Command cho từng request.

Mọi repository trong một request dùng chung một AsyncSession vì FastAPI cache kết quả `get_db`
trong phạm vi request. Test thay DB chỉ cần override `get_db`.
Các đối tượng sống suốt vòng đời app (EventBus, ConnectionManager, lịch sử command) nằm ở `app.state`.
"""

from collections.abc import Callable
from datetime import datetime
from typing import Annotated

from fastapi import Depends, Request, WebSocket
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.connection_manager import ConnectionManager
from app.core.database import get_db
from app.core.exceptions import AuthenticationError
from app.model.entities import User
from app.model.entities.base import utc_now
from app.model.patterns.command import CommandHistory, CommandHistoryRegistry
from app.model.patterns.facade.project_facade import ProjectFacade
from app.model.patterns.factory import TaskFactory, default_task_factory
from app.model.patterns.observer import EventBus
from app.model.patterns.proxy import (
    AssignmentAccessProxy,
    ProjectAccessChecker,
    ProjectAccessProxy,
    StatisticsAccessProxy,
    TaskAccessProxy,
)
from app.model.patterns.strategy.assignment import AssignmentAdvisor, default_assignment_advisor
from app.model.patterns.strategy.statistics import StatisticsCalculator, default_statistics_calculator
from app.model.repositories.activity_log_repository import ActivityLogRepository
from app.model.repositories.board_repository import BoardRepository
from app.model.repositories.comment_repository import CommentRepository
from app.model.repositories.member_repository import ProjectMemberRepository
from app.model.repositories.notification_repository import NotificationRepository
from app.model.repositories.project_repository import ProjectRepository
from app.model.repositories.statistics_repository import StatisticsRepository
from app.model.repositories.task_repository import TaskRepository
from app.model.repositories.unit_of_work import UnitOfWork
from app.model.repositories.user_repository import UserRepository
from app.model.services.assignment_service import AbstractAssignmentService, AssignmentService
from app.model.services.auth_service import AuthService
from app.model.services.statistics_service import AbstractStatisticsService, StatisticsService
from app.model.services.notification_service import NotificationService
from app.model.services.project_service import AbstractProjectService, ProjectService
from app.model.services.task_service import AbstractTaskService, TaskService

DbSession = Annotated[AsyncSession, Depends(get_db)]
AppSettings = Annotated[Settings, Depends(get_settings)]

# auto_error=False: tự ném AuthenticationError để lỗi có cùng định dạng JSON với các lỗi khác
oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl=f"{get_settings().api_prefix}/auth/token", auto_error=False
)


# ---------- Đối tượng cấp ứng dụng (app.state) ----------
def get_event_bus(request: Request) -> EventBus:
    bus: EventBus = request.app.state.event_bus
    return bus


def get_command_registry(request: Request) -> CommandHistoryRegistry:
    registry: CommandHistoryRegistry = request.app.state.command_histories
    return registry


EventBusDep = Annotated[EventBus, Depends(get_event_bus)]


# ---------- Repository / UnitOfWork ----------
def get_unit_of_work(session: DbSession) -> UnitOfWork:
    return UnitOfWork(session)


def get_user_repository(session: DbSession) -> UserRepository:
    return UserRepository(session)


def get_project_repository(session: DbSession) -> ProjectRepository:
    return ProjectRepository(session)


def get_member_repository(session: DbSession) -> ProjectMemberRepository:
    return ProjectMemberRepository(session)


def get_board_repository(session: DbSession) -> BoardRepository:
    return BoardRepository(session)


def get_task_repository(session: DbSession) -> TaskRepository:
    return TaskRepository(session)


def get_comment_repository(session: DbSession) -> CommentRepository:
    return CommentRepository(session)


def get_activity_repository(session: DbSession) -> ActivityLogRepository:
    return ActivityLogRepository(session)


def get_notification_repository(session: DbSession) -> NotificationRepository:
    return NotificationRepository(session)


UowDep = Annotated[UnitOfWork, Depends(get_unit_of_work)]
UserRepoDep = Annotated[UserRepository, Depends(get_user_repository)]
ProjectRepoDep = Annotated[ProjectRepository, Depends(get_project_repository)]
MemberRepoDep = Annotated[ProjectMemberRepository, Depends(get_member_repository)]
BoardRepoDep = Annotated[BoardRepository, Depends(get_board_repository)]
TaskRepoDep = Annotated[TaskRepository, Depends(get_task_repository)]
CommentRepoDep = Annotated[CommentRepository, Depends(get_comment_repository)]
ActivityRepoDep = Annotated[ActivityLogRepository, Depends(get_activity_repository)]
NotificationRepoDep = Annotated[NotificationRepository, Depends(get_notification_repository)]


# ---------- Auth ----------
def get_auth_service(user_repo: UserRepoDep, uow: UowDep, settings: AppSettings) -> AuthService:
    return AuthService(user_repo, uow, settings)


AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]


async def get_current_user(
    token: Annotated[str | None, Depends(oauth2_scheme)],
    auth_service: AuthServiceDep,
) -> User:
    """Lấy user từ header `Authorization: Bearer <token>`; thiếu/sai token -> 401."""
    if not token:
        raise AuthenticationError("Chưa đăng nhập")
    return await auth_service.get_user_from_token(token)


CurrentUser = Annotated[User, Depends(get_current_user)]


async def authenticate_websocket(websocket: WebSocket, token: str) -> User:
    """WebSocket không gửi được header Authorization từ trình duyệt -> token nằm ở query string.
    Mở session ngắn chỉ để xác thực, không giữ session suốt thời gian kết nối."""
    async with websocket.app.state.session_factory() as session:
        service = AuthService(UserRepository(session), UnitOfWork(session), get_settings())
        return await service.get_user_from_token(token)


def get_connection_manager(websocket: WebSocket) -> ConnectionManager:
    manager: ConnectionManager = websocket.app.state.connection_manager
    return manager


# ---------- Project ----------
def get_project_service(
    project_repo: ProjectRepoDep,
    member_repo: MemberRepoDep,
    user_repo: UserRepoDep,
    uow: UowDep,
    activity_repo: ActivityRepoDep,
    event_bus: EventBusDep,
    current_user: CurrentUser,
) -> ProjectService:
    return ProjectService(
        project_repo, member_repo, user_repo, uow, activity_repo, event_bus, actor_id=current_user.id
    )


def get_project_access_proxy(
    service: Annotated[ProjectService, Depends(get_project_service)],
    project_repo: ProjectRepoDep,
    member_repo: MemberRepoDep,
    current_user: CurrentUser,
) -> AbstractProjectService:
    """Controller nhận AbstractProjectService — thực chất là Proxy bọc ProjectService."""
    return ProjectAccessProxy(service, project_repo, member_repo, current_user)


def get_project_facade(
    project_repo: ProjectRepoDep,
    member_repo: MemberRepoDep,
    board_repo: BoardRepoDep,
    uow: UowDep,
    event_bus: EventBusDep,
) -> ProjectFacade:
    return ProjectFacade(project_repo, member_repo, board_repo, uow, event_bus)


ProjectServiceDep = Annotated[ProjectService, Depends(get_project_service)]
GuardedProjectServiceDep = Annotated[AbstractProjectService, Depends(get_project_access_proxy)]
ProjectFacadeDep = Annotated[ProjectFacade, Depends(get_project_facade)]


# ---------- Task ----------
def get_task_factory() -> TaskFactory:
    """Factory không giữ trạng thái -> dùng chung một instance; test có thể override."""
    return default_task_factory


def get_access_checker(
    project_repo: ProjectRepoDep, member_repo: MemberRepoDep, current_user: CurrentUser
) -> ProjectAccessChecker:
    return ProjectAccessChecker(project_repo, member_repo, current_user)


def get_task_service(
    task_repo: TaskRepoDep,
    board_repo: BoardRepoDep,
    member_repo: MemberRepoDep,
    comment_repo: CommentRepoDep,
    uow: UowDep,
    factory: Annotated[TaskFactory, Depends(get_task_factory)],
    event_bus: EventBusDep,
    current_user: CurrentUser,
) -> TaskService:
    return TaskService(
        task_repo, board_repo, member_repo, comment_repo, uow, factory, event_bus, actor_id=current_user.id
    )


def get_task_access_proxy(
    service: Annotated[TaskService, Depends(get_task_service)],
    checker: Annotated[ProjectAccessChecker, Depends(get_access_checker)],
    task_repo: TaskRepoDep,
) -> AbstractTaskService:
    return TaskAccessProxy(service, checker, task_repo)


GuardedTaskServiceDep = Annotated[AbstractTaskService, Depends(get_task_access_proxy)]


# ---------- Command (undo/redo theo từng người dùng) ----------
def get_command_history(
    registry: Annotated[CommandHistoryRegistry, Depends(get_command_registry)],
    current_user: CurrentUser,
) -> CommandHistory:
    return registry.for_user(current_user.id)


CommandHistoryDep = Annotated[CommandHistory, Depends(get_command_history)]


# ---------- Notification ----------
def get_notification_service(
    repo: NotificationRepoDep, uow: UowDep, current_user: CurrentUser
) -> NotificationService:
    return NotificationService(repo, uow, current_user.id)


NotificationServiceDep = Annotated[NotificationService, Depends(get_notification_service)]


# ---------- Thống kê & gợi ý phân công (Strategy) ----------
def get_clock() -> Callable[[], datetime]:
    """Nguồn thời gian hiện tại; test override để có số liệu cố định."""
    return utc_now


def get_statistics_calculator() -> StatisticsCalculator:
    return default_statistics_calculator


def get_assignment_advisor() -> AssignmentAdvisor:
    return default_assignment_advisor


def get_statistics_repository(session: DbSession) -> StatisticsRepository:
    return StatisticsRepository(session)


StatisticsRepoDep = Annotated[StatisticsRepository, Depends(get_statistics_repository)]
AccessCheckerDep = Annotated[ProjectAccessChecker, Depends(get_access_checker)]


def get_statistics_service(
    source: StatisticsRepoDep,
    calculator: Annotated[StatisticsCalculator, Depends(get_statistics_calculator)],
    clock: Annotated[Callable[[], datetime], Depends(get_clock)],
    checker: AccessCheckerDep,
) -> AbstractStatisticsService:
    return StatisticsAccessProxy(StatisticsService(source, calculator, clock), checker)


def get_assignment_service(
    source: StatisticsRepoDep,
    advisor: Annotated[AssignmentAdvisor, Depends(get_assignment_advisor)],
    task_service: GuardedTaskServiceDep,
    checker: AccessCheckerDep,
    task_repo: TaskRepoDep,
) -> AbstractAssignmentService:
    return AssignmentAccessProxy(AssignmentService(source, advisor, task_service), checker, task_repo)


StatisticsServiceDep = Annotated[AbstractStatisticsService, Depends(get_statistics_service)]
AssignmentServiceDep = Annotated[AbstractAssignmentService, Depends(get_assignment_service)]
StatisticsCalculatorDep = Annotated[StatisticsCalculator, Depends(get_statistics_calculator)]
AssignmentAdvisorDep = Annotated[AssignmentAdvisor, Depends(get_assignment_advisor)]
