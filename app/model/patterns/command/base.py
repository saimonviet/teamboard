"""
Pattern: Command
- Command (trừu tượng): TaskCommand — `execute(receiver)` và `undo(receiver)`.
- Concrete Command: MoveTaskCommand — đóng gói một lần kéo thả / đổi trạng thái task.
- Receiver: AbstractTaskService (thực tế là TaskAccessProxy -> TaskService) — nơi làm việc thật.
- Invoker: CommandHistory — chạy command, giữ ngăn xếp undo/redo riêng cho từng người dùng.
Lý do dùng: biến "hành động" thành đối tượng lưu được -> hoàn tác / làm lại được.

Điểm thiết kế: command KHÔNG giữ tham chiếu tới service, receiver được truyền vào mỗi lần
execute/undo. Vì service gắn với session của MỘT request, còn undo xảy ra ở request khác
-> mỗi lần undo dùng service mới (và vẫn đi qua Proxy kiểm tra quyền + State kiểm tra vòng đời).
"""

from abc import ABC, abstractmethod

from app.views.task import TaskMoveResult
from app.model.services.task_service import AbstractTaskService


class TaskCommand(ABC):
    """Command trừu tượng thao tác trên task."""

    @property
    @abstractmethod
    def description(self) -> str: ...

    @abstractmethod
    async def execute(self, receiver: AbstractTaskService) -> TaskMoveResult: ...

    @abstractmethod
    async def undo(self, receiver: AbstractTaskService) -> TaskMoveResult: ...
