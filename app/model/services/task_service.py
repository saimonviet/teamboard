"""Nghiệp vụ Task & Board.

Phối hợp các pattern:
- Factory (TaskFactory): tạo task theo loại.
- Composite (build_task_forest): tính % tiến độ task cha từ task con.
- State (TaskLifecycle): mọi thay đổi trạng thái đều phải qua State để kiểm tra hợp lệ.
- Proxy (TaskAccessProxy): kiểm tra quyền trước khi vào service này (Subject = AbstractTaskService).
- Observer (EventBus): sau khi commit, phát domain event; Service không gọi trực tiếp module thông báo/nhật ký.
"""

from abc import ABC, abstractmethod

from app.core.exceptions import BusinessRuleError, NotFoundError
from app.model.events.domain_events import (
    CommentAdded,
    DomainEvent,
    TaskAssigned,
    TaskCreated,
    TaskDeleted,
    TaskStatusChanged,
)
from app.model.entities import BoardColumn, Comment, Task, TaskStatus
from app.model.patterns.composite import build_task_forest
from app.model.patterns.factory import TaskFactory
from app.model.patterns.observer import EventBus
from app.model.patterns.state import TaskLifecycle
from app.model.repositories.board_repository import BoardRepository
from app.model.repositories.comment_repository import CommentRepository
from app.model.repositories.member_repository import ProjectMemberRepository
from app.model.repositories.task_repository import TaskRepository
from app.model.repositories.unit_of_work import UnitOfWork
from app.views.comment import CommentCreate, CommentRead
from app.views.task import (
    BoardView,
    TaskCreate,
    TaskDetail,
    TaskMove,
    TaskMoveResult,
    TaskUpdate,
)
from app.views.task_presenter import build_board_view, build_task_detail

COMMENT_PREVIEW_LENGTH = 100


class AbstractTaskService(ABC):
    """Subject (Proxy pattern) và Receiver (Command pattern) cho các thao tác task/board."""

    @abstractmethod
    async def get_board(self, project_id: int) -> BoardView: ...

    @abstractmethod
    async def create_task(self, project_id: int, data: TaskCreate, creator_id: int) -> TaskDetail: ...

    @abstractmethod
    async def get_task(self, task_id: int) -> TaskDetail: ...

    @abstractmethod
    async def update_task(self, task_id: int, data: TaskUpdate) -> TaskDetail: ...

    @abstractmethod
    async def delete_task(self, task_id: int) -> None: ...

    @abstractmethod
    async def move_task(self, task_id: int, data: TaskMove) -> TaskMoveResult: ...

    @abstractmethod
    async def change_status(self, task_id: int, status: TaskStatus) -> TaskMoveResult: ...

    @abstractmethod
    async def list_comments(self, task_id: int) -> list[CommentRead]: ...

    @abstractmethod
    async def add_comment(self, task_id: int, data: CommentCreate, author_id: int) -> CommentRead: ...


class TaskService(AbstractTaskService):
    """RealSubject: nghiệp vụ task, truy cập dữ liệu qua Repository."""

    def __init__(
        self,
        task_repo: TaskRepository,
        board_repo: BoardRepository,
        member_repo: ProjectMemberRepository,
        comment_repo: CommentRepository,
        uow: UnitOfWork,
        factory: TaskFactory,
        event_bus: EventBus | None = None,
        actor_id: int | None = None,
    ) -> None:
        self.tasks = task_repo
        self.boards = board_repo
        self.members = member_repo
        self.comments = comment_repo
        self.uow = uow
        self.factory = factory
        self.events = event_bus or EventBus()  # bus rỗng nếu không cần phát event (vd: unit test)
        self.actor_id = actor_id

    # ---------- Board ----------
    async def get_board(self, project_id: int) -> BoardView:
        board = await self.boards.get_by_project(project_id)
        if board is None:
            raise NotFoundError("Dự án chưa có board")
        tasks = await self.tasks.list_by_project(project_id)
        return build_board_view(board, tasks, build_task_forest(tasks))

    # ---------- CRUD ----------
    async def create_task(self, project_id: int, data: TaskCreate, creator_id: int) -> TaskDetail:
        board = await self.boards.get_by_project(project_id)
        if board is None:
            raise NotFoundError("Dự án chưa có board")
        todo_column = await self.boards.first_column_with_status(board.id, TaskStatus.TODO)
        if todo_column is None:
            raise BusinessRuleError("Board không có cột To Do để đặt task mới")

        parent: Task | None = None
        if data.parent_id is not None:
            parent = await self.tasks.get(data.parent_id)
            if parent is None or parent.project_id != project_id:
                raise NotFoundError("Không tìm thấy task cha trong dự án")
            if parent.status == TaskStatus.DONE:
                raise BusinessRuleError("Task cha đã hoàn thành, hãy mở lại trước khi thêm task con")
        if data.assignee_id is not None:
            await self._ensure_member(project_id, data.assignee_id)

        task = self.factory.create(
            data,
            project_id=project_id,
            column_id=todo_column.id,
            creator_id=creator_id,
            position=await self.tasks.next_position(todo_column.id),
            parent=parent,
        )
        await self.tasks.add(task)
        await self.uow.commit()

        events: list[DomainEvent] = [
            TaskCreated(
                project_id=project_id,
                actor_id=creator_id,
                task_id=task.id,
                title=task.title,
                task_type=task.task_type,
                parent_id=task.parent_id,
            )
        ]
        if task.assignee_id is not None:
            events.append(
                TaskAssigned(
                    project_id=project_id,
                    actor_id=creator_id,
                    task_id=task.id,
                    title=task.title,
                    assignee_id=task.assignee_id,
                )
            )
        await self.events.publish_all(events)
        return await self.get_task(task.id)

    async def get_task(self, task_id: int) -> TaskDetail:
        task = await self._get_task_or_404(task_id)
        # Nạp cả dự án một lần rồi dựng cây Composite (không lazy-load, không N+1)
        forest = build_task_forest(await self.tasks.list_by_project(task.project_id))
        return build_task_detail(forest[task_id])

    async def update_task(self, task_id: int, data: TaskUpdate) -> TaskDetail:
        task = await self._get_task_or_404(task_id)
        previous_assignee = task.assignee_id
        changes = data.model_dump(exclude_unset=True)
        if changes.get("assignee_id") is not None:
            await self._ensure_member(task.project_id, changes["assignee_id"])
        for field, value in changes.items():
            setattr(task, field, value)
        if task.assignee_id != previous_assignee:
            task.deadline_reminded_for = None  # người phụ trách mới cũng cần được nhắc hạn
        await self.uow.commit()

        if task.assignee_id is not None and task.assignee_id != previous_assignee:
            await self.events.publish(
                TaskAssigned(
                    project_id=task.project_id,
                    actor_id=self.actor_id,
                    task_id=task.id,
                    title=task.title,
                    assignee_id=task.assignee_id,
                    previous_assignee_id=previous_assignee,
                )
            )
        return await self.get_task(task_id)

    async def delete_task(self, task_id: int) -> None:
        task = await self._get_task_or_404(task_id)
        event = TaskDeleted(
            project_id=task.project_id, actor_id=self.actor_id, task_id=task.id, title=task.title
        )
        await self.tasks.delete(task)  # task con bị xóa theo (ON DELETE CASCADE)
        await self.uow.commit()
        await self.events.publish(event)

    # ---------- Di chuyển / đổi trạng thái ----------
    async def move_task(self, task_id: int, data: TaskMove) -> TaskMoveResult:
        task = await self._get_task_or_404(task_id)
        column = await self._get_column_of_project(task.project_id, data.column_id)
        return await self._move(task, column, data.position)

    async def change_status(self, task_id: int, status: TaskStatus) -> TaskMoveResult:
        """Đổi trạng thái không qua kéo thả: đưa task tới cuối cột đầu tiên có trạng thái đó."""
        task = await self._get_task_or_404(task_id)
        board = await self.boards.get_by_project(task.project_id)
        column = (
            await self.boards.first_column_with_status(board.id, status) if board is not None else None
        )
        if column is None:
            raise NotFoundError(f"Board không có cột cho trạng thái '{status.value}'")
        return await self._move(task, column, position=None)

    async def _move(self, task: Task, target: BoardColumn, position: int | None) -> TaskMoveResult:
        from_column_id, from_position, from_status = task.column_id, task.position, task.status

        # 1) State: hỏi vòng đời xem có được chuyển trạng thái không (ném lỗi nếu không)
        if target.status != task.status:
            lifecycle = TaskLifecycle(task, await self.tasks.list_child_statuses(task.id))
            lifecycle.transition_to(target.status)

        # 2) Sắp xếp lại vị trí trong cột nguồn & cột đích (đánh số liên tục 0..n-1)
        same_column = from_column_id == target.id
        target_tasks = [t for t in await self.tasks.list_by_column(target.id) if t.id != task.id]
        index = len(target_tasks) if position is None else min(position, len(target_tasks))
        target_tasks.insert(index, task)
        task.column_id = target.id
        _renumber(target_tasks)

        if not same_column and from_column_id is not None:
            source_tasks = [t for t in await self.tasks.list_by_column(from_column_id) if t.id != task.id]
            _renumber(source_tasks)

        await self.uow.commit()

        if task.status != from_status:
            await self.events.publish(
                TaskStatusChanged(
                    project_id=task.project_id,
                    actor_id=self.actor_id,
                    task_id=task.id,
                    title=task.title,
                    from_status=from_status,
                    to_status=task.status,
                    assignee_id=task.assignee_id,
                    creator_id=task.creator_id,
                )
            )
        return TaskMoveResult(
            task_id=task.id,
            from_column_id=from_column_id,
            from_position=from_position,
            from_status=from_status,
            to_column_id=target.id,
            to_position=index,
            to_status=task.status,
        )

    # ---------- Bình luận ----------
    async def list_comments(self, task_id: int) -> list[CommentRead]:
        await self._get_task_or_404(task_id)
        return [CommentRead.model_validate(c) for c in await self.comments.list_by_task(task_id)]

    async def add_comment(self, task_id: int, data: CommentCreate, author_id: int) -> CommentRead:
        task = await self._get_task_or_404(task_id)
        comment = await self.comments.add(Comment(task_id=task.id, author_id=author_id, content=data.content))
        await self.uow.commit()

        await self.events.publish(
            CommentAdded(
                project_id=task.project_id,
                actor_id=author_id,
                comment_id=comment.id,
                task_id=task.id,
                task_title=task.title,
                preview=data.content[:COMMENT_PREVIEW_LENGTH],
                assignee_id=task.assignee_id,
                creator_id=task.creator_id,
            )
        )
        loaded = await self.comments.get_with_author(comment.id)
        return CommentRead.model_validate(loaded or comment)

    # ---------- Helpers ----------
    async def _get_task_or_404(self, task_id: int) -> Task:
        task = await self.tasks.get(task_id)
        if task is None:
            raise NotFoundError("Không tìm thấy task")
        return task

    async def _get_column_of_project(self, project_id: int, column_id: int) -> BoardColumn:
        board = await self.boards.get_by_project(project_id)
        column = await self.boards.get_column(column_id)
        if board is None or column is None or column.board_id != board.id:
            raise NotFoundError("Cột không thuộc board của dự án")
        return column

    async def _ensure_member(self, project_id: int, user_id: int) -> None:
        if await self.members.get_membership(project_id, user_id) is None:
            raise BusinessRuleError("Người được giao phải là thành viên của dự án")


def _renumber(tasks: list[Task]) -> None:
    for index, item in enumerate(tasks):
        if item.position != index:
            item.position = index
