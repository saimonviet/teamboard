"""
Pattern: Facade
- Facade: ProjectFacade — cung cấp một lời gọi đơn giản `create_project(owner, data)`.
- Các hệ thống con được che giấu: ProjectRepository (tạo dự án), ProjectMemberRepository
  (gán người tạo làm Owner), BoardRepository (tạo Board + 4 cột mặc định), UnitOfWork (transaction).
Lý do dùng: tạo dự án là một quy trình nhiều bước, nhiều bảng, phải nguyên tử (lỗi giữa chừng
thì rollback toàn bộ). Controller chỉ gọi một hàm, không cần biết thứ tự hay các thành phần bên trong.
Sau khi commit, Facade phát event ProjectCreated (Observer) — Controller không cần biết.
"""

from typing import Final

from app.core.exceptions import NotFoundError
from app.model.events.domain_events import ProjectCreated
from app.model.entities import Project, ProjectMember, ProjectRole, TaskStatus, User
from app.model.patterns.observer import EventBus
from app.model.repositories.board_repository import BoardRepository
from app.model.repositories.member_repository import ProjectMemberRepository
from app.model.repositories.project_repository import ProjectRepository
from app.model.repositories.unit_of_work import UnitOfWork
from app.views.project import ProjectCreate

DEFAULT_COLUMNS: Final[tuple[tuple[str, TaskStatus], ...]] = (
    ("To Do", TaskStatus.TODO),
    ("In Progress", TaskStatus.IN_PROGRESS),
    ("Review", TaskStatus.REVIEW),
    ("Done", TaskStatus.DONE),
)


class ProjectFacade:
    """Facade cho quy trình khởi tạo dự án: Project + Owner + Board + cột mặc định trong một transaction."""

    def __init__(
        self,
        project_repo: ProjectRepository,
        member_repo: ProjectMemberRepository,
        board_repo: BoardRepository,
        uow: UnitOfWork,
        event_bus: EventBus | None = None,
    ) -> None:
        self._projects = project_repo
        self._members = member_repo
        self._boards = board_repo
        self._uow = uow
        self._events = event_bus or EventBus()

    async def create_project(self, owner: User, data: ProjectCreate) -> Project:
        try:
            project = await self._projects.add(
                Project(name=data.name, description=data.description, owner_id=owner.id)
            )
            await self._members.add(
                ProjectMember(project_id=project.id, user_id=owner.id, role=ProjectRole.OWNER)
            )
            await self._boards.create_with_columns(
                project_id=project.id,
                name=f"{project.name} Board",
                columns=DEFAULT_COLUMNS,
            )
            await self._uow.commit()
        except Exception:
            await self._uow.rollback()
            raise

        await self._events.publish(
            ProjectCreated(project_id=project.id, actor_id=owner.id, project_name=project.name)
        )
        detail = await self._projects.get_detail(project.id)
        if detail is None:  # không xảy ra trong điều kiện bình thường
            raise NotFoundError("Không tìm thấy dự án vừa tạo")
        return detail
