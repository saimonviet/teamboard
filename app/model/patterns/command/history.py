import asyncio
from collections import deque

from app.core.exceptions import NotFoundError, NothingToUndoError
from app.model.patterns.command.base import TaskCommand
from app.views.task import TaskMoveResult
from app.model.services.task_service import AbstractTaskService


class CommandHistory:
    """Invoker: thực thi command và quản lý ngăn xếp undo/redo của MỘT người dùng.

    - Thực thi command mới -> đẩy vào undo, xóa sạch redo (nhánh lịch sử cũ không còn hợp lệ).
    - Ngăn undo có giới hạn (deque maxlen) -> command quá cũ tự bị bỏ.
    - Undo/redo thất bại vì quyền/State -> command giữ nguyên chỗ; task đã bị xóa (404) -> bỏ command.
    - Lock tránh hai request song song của cùng người dùng làm rối ngăn xếp.
    """

    def __init__(self, limit: int = 50) -> None:
        self._undo: deque[TaskCommand] = deque(maxlen=limit)
        self._redo: list[TaskCommand] = []
        self._lock = asyncio.Lock()

    @property
    def can_undo(self) -> bool:
        return bool(self._undo)

    @property
    def can_redo(self) -> bool:
        return bool(self._redo)

    def undo_descriptions(self) -> list[str]:
        """Mới nhất trước."""
        return [command.description for command in reversed(self._undo)]

    def redo_descriptions(self) -> list[str]:
        return [command.description for command in reversed(self._redo)]

    async def execute(self, command: TaskCommand, receiver: AbstractTaskService) -> TaskMoveResult:
        async with self._lock:
            result = await command.execute(receiver)  # lỗi -> không ghi vào lịch sử
            self._undo.append(command)
            self._redo.clear()
            return result

    async def undo(self, receiver: AbstractTaskService) -> tuple[TaskCommand, TaskMoveResult]:
        async with self._lock:
            if not self._undo:
                raise NothingToUndoError("Không có thao tác nào để hoàn tác")
            command = self._undo[-1]
            try:
                result = await command.undo(receiver)
            except NotFoundError:
                self._undo.pop()  # task không còn -> command vô nghĩa
                raise
            self._undo.pop()
            self._redo.append(command)
            return command, result

    async def redo(self, receiver: AbstractTaskService) -> tuple[TaskCommand, TaskMoveResult]:
        async with self._lock:
            if not self._redo:
                raise NothingToUndoError("Không có thao tác nào để làm lại")
            command = self._redo[-1]
            try:
                result = await command.execute(receiver)
            except NotFoundError:
                self._redo.pop()
                raise
            self._redo.pop()
            self._undo.append(command)
            return command, result


class CommandHistoryRegistry:
    """Giữ CommandHistory riêng cho từng user (trong bộ nhớ, mất khi restart server)."""

    def __init__(self, limit: int = 50) -> None:
        self._limit = limit
        self._histories: dict[int, CommandHistory] = {}

    def for_user(self, user_id: int) -> CommandHistory:
        if user_id not in self._histories:
            self._histories[user_id] = CommandHistory(self._limit)
        return self._histories[user_id]
