"""
Pattern: Proxy (Protection Proxy) cho Task
- Subject: AbstractTaskService; RealSubject: TaskService; Proxy: TaskAccessProxy.
Với thao tác theo task_id, Proxy tra project_id của task rồi kiểm tra vai trò trong dự án đó.
Logic kiểm tra dùng chung ProjectAccessChecker với ProjectAccessProxy.
"""

from app.core.exceptions import NotFoundError
from app.model.entities import TaskStatus
from app.model.patterns.proxy.access_checker import ProjectAccessChecker
from app.model.patterns.proxy.permissions import ProjectPermission
from app.model.repositories.task_repository import TaskRepository
from app.views.comment import CommentCreate, CommentRead
from app.views.task import (
    BoardView,
    TaskCreate,
    TaskDetail,
    TaskMove,
    TaskMoveResult,
    TaskUpdate,
)
from app.model.services.task_service import AbstractTaskService


class TaskAccessProxy(AbstractTaskService):
    """Proxy kiểm tra quyền trên task/board trước khi ủy quyền cho TaskService."""

    def __init__(
        self,
        real_service: AbstractTaskService,
        checker: ProjectAccessChecker,
        task_repo: TaskRepository,
    ) -> None:
        self._real = real_service
        self._checker = checker
        self._tasks = task_repo

    async def _ensure_on_task(self, task_id: int, permission: ProjectPermission) -> None:
        project_id = await self._tasks.get_project_id(task_id)
        if project_id is None:
            raise NotFoundError("Không tìm thấy task")
        await self._checker.ensure(project_id, permission)

    async def get_board(self, project_id: int) -> BoardView:
        await self._checker.ensure(project_id, ProjectPermission.VIEW_PROJECT)
        return await self._real.get_board(project_id)

    async def create_task(self, project_id: int, data: TaskCreate, creator_id: int) -> TaskDetail:
        await self._checker.ensure(project_id, ProjectPermission.CREATE_TASK)
        return await self._real.create_task(project_id, data, creator_id)

    async def get_task(self, task_id: int) -> TaskDetail:
        await self._ensure_on_task(task_id, ProjectPermission.VIEW_PROJECT)
        return await self._real.get_task(task_id)

    async def update_task(self, task_id: int, data: TaskUpdate) -> TaskDetail:
        await self._ensure_on_task(task_id, ProjectPermission.UPDATE_TASK)
        return await self._real.update_task(task_id, data)

    async def delete_task(self, task_id: int) -> None:
        await self._ensure_on_task(task_id, ProjectPermission.DELETE_TASK)
        await self._real.delete_task(task_id)

    async def move_task(self, task_id: int, data: TaskMove) -> TaskMoveResult:
        await self._ensure_on_task(task_id, ProjectPermission.MOVE_TASK)
        return await self._real.move_task(task_id, data)

    async def change_status(self, task_id: int, status: TaskStatus) -> TaskMoveResult:
        await self._ensure_on_task(task_id, ProjectPermission.MOVE_TASK)
        return await self._real.change_status(task_id, status)

    async def list_comments(self, task_id: int) -> list[CommentRead]:
        await self._ensure_on_task(task_id, ProjectPermission.VIEW_PROJECT)
        return await self._real.list_comments(task_id)

    async def add_comment(self, task_id: int, data: CommentCreate, author_id: int) -> CommentRead:
        await self._ensure_on_task(task_id, ProjectPermission.COMMENT_TASK)
        return await self._real.add_comment(task_id, data, author_id)
