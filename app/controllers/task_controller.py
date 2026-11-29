"""Controller Board & Task (MVC): chỉ nhận request và gọi AbstractTaskService (thực chất là TaskAccessProxy).
Kéo thả / đổi trạng thái đi qua CommandHistory (Invoker) để hoàn tác được."""

from fastapi import APIRouter, status

from app.controllers.dependencies import CommandHistoryDep, CurrentUser, GuardedTaskServiceDep
from app.model.patterns.command import MoveTaskCommand
from app.views.comment import CommentCreate, CommentRead
from app.views.task import (
    BoardView,
    TaskCreate,
    TaskDetail,
    TaskMove,
    TaskMoveResult,
    TaskStatusChange,
    TaskUpdate,
)

router = APIRouter(tags=["tasks"])


@router.get("/projects/{project_id}/board", response_model=BoardView)
async def get_board(project_id: int, service: GuardedTaskServiceDep) -> BoardView:
    """Board theo cột; mỗi thẻ task có % tiến độ (Composite) và các trạng thái được phép chuyển (State)."""
    return await service.get_board(project_id)


@router.post(
    "/projects/{project_id}/tasks", response_model=TaskDetail, status_code=status.HTTP_201_CREATED
)
async def create_task(
    project_id: int, data: TaskCreate, current_user: CurrentUser, service: GuardedTaskServiceDep
) -> TaskDetail:
    """Tạo task qua TaskFactory (theo task_type). Truyền parent_id để tạo task con."""
    return await service.create_task(project_id, data, creator_id=current_user.id)


@router.get("/tasks/{task_id}", response_model=TaskDetail)
async def get_task(task_id: int, service: GuardedTaskServiceDep) -> TaskDetail:
    return await service.get_task(task_id)


@router.patch("/tasks/{task_id}", response_model=TaskDetail)
async def update_task(task_id: int, data: TaskUpdate, service: GuardedTaskServiceDep) -> TaskDetail:
    return await service.update_task(task_id, data)


@router.delete("/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_task(task_id: int, service: GuardedTaskServiceDep) -> None:
    await service.delete_task(task_id)


@router.post("/tasks/{task_id}/move", response_model=TaskMoveResult)
async def move_task(
    task_id: int, data: TaskMove, service: GuardedTaskServiceDep, history: CommandHistoryDep
) -> TaskMoveResult:
    """Kéo thả task sang cột/vị trí mới (hoàn tác được). Chuyển trạng thái không hợp lệ -> 409."""
    command = MoveTaskCommand.to_column(task_id, data.column_id, data.position)
    return await history.execute(command, service)


@router.post("/tasks/{task_id}/status", response_model=TaskMoveResult)
async def change_status(
    task_id: int, data: TaskStatusChange, service: GuardedTaskServiceDep, history: CommandHistoryDep
) -> TaskMoveResult:
    """Đổi trạng thái (đưa task về cuối cột tương ứng), hoàn tác được. Cùng quy tắc State như kéo thả."""
    return await history.execute(MoveTaskCommand.to_status(task_id, data.status), service)


@router.get("/tasks/{task_id}/comments", response_model=list[CommentRead])
async def list_comments(task_id: int, service: GuardedTaskServiceDep) -> list[CommentRead]:
    return await service.list_comments(task_id)


@router.post(
    "/tasks/{task_id}/comments", response_model=CommentRead, status_code=status.HTTP_201_CREATED
)
async def add_comment(
    task_id: int, data: CommentCreate, current_user: CurrentUser, service: GuardedTaskServiceDep
) -> CommentRead:
    return await service.add_comment(task_id, data, author_id=current_user.id)
