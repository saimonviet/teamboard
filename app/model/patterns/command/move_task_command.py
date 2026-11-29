from app.core.exceptions import BusinessRuleError
from app.model.entities import TaskStatus
from app.model.entities.enums import TASK_STATUS_LABELS
from app.model.patterns.command.base import TaskCommand
from app.views.task import TaskMove, TaskMoveResult
from app.model.services.task_service import AbstractTaskService


class MoveTaskCommand(TaskCommand):
    """Concrete Command: di chuyển task (tới cột + vị trí, hoặc tới một trạng thái).

    - execute(): gọi receiver di chuyển task, GHI LẠI vị trí cũ (cột, vị trí, trạng thái).
    - undo(): đưa task về đúng cột + vị trí cũ. Vẫn qua State: nếu bước lùi không hợp lệ
      theo vòng đời (vd: hoàn tác Done -> In Progress sẽ là In Progress -> Done) thì bị từ chối 409
      và command vẫn nằm trong lịch sử.
    - redo = execute() lại với cùng đích, ghi nhận lại vị trí cũ mới.
    """

    def __init__(
        self,
        task_id: int,
        *,
        column_id: int | None = None,
        position: int | None = None,
        status: TaskStatus | None = None,
    ) -> None:
        if (column_id is None) == (status is None):
            raise ValueError("Cần đúng một trong hai: column_id hoặc status")
        self.task_id = task_id
        self.column_id = column_id
        self.position = position
        self.status = status
        self.last_result: TaskMoveResult | None = None

    @classmethod
    def to_column(cls, task_id: int, column_id: int, position: int) -> "MoveTaskCommand":
        return cls(task_id, column_id=column_id, position=position)

    @classmethod
    def to_status(cls, task_id: int, status: TaskStatus) -> "MoveTaskCommand":
        return cls(task_id, status=status)

    @property
    def description(self) -> str:
        if self.last_result is None:
            return f"Di chuyển task #{self.task_id}"
        r = self.last_result
        if r.from_status != r.to_status:
            old, new = TASK_STATUS_LABELS[r.from_status], TASK_STATUS_LABELS[r.to_status]
            return f"Chuyển task #{self.task_id} từ {old} sang {new}"
        return f"Sắp xếp task #{self.task_id} từ vị trí {r.from_position} tới {r.to_position}"

    async def execute(self, receiver: AbstractTaskService) -> TaskMoveResult:
        if self.column_id is not None:
            result = await receiver.move_task(
                self.task_id, TaskMove(column_id=self.column_id, position=self.position or 0)
            )
        else:
            assert self.status is not None
            result = await receiver.change_status(self.task_id, self.status)
        self.last_result = result
        return result

    async def undo(self, receiver: AbstractTaskService) -> TaskMoveResult:
        previous = self.last_result
        if previous is None:
            raise BusinessRuleError("Command chưa được thực hiện nên không thể hoàn tác")
        if previous.from_column_id is None:
            raise BusinessRuleError("Không xác định được cột ban đầu của task để hoàn tác")
        return await receiver.move_task(
            self.task_id,
            TaskMove(column_id=previous.from_column_id, position=previous.from_position),
        )
