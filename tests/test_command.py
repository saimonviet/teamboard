"""Unit test Command pattern với một Receiver giả trong bộ nhớ (vẫn dùng State thật)."""

from typing import Any, NoReturn

import pytest

from app.core.exceptions import InvalidTransitionError, NotFoundError, NothingToUndoError
from app.model.entities import Task, TaskStatus
from app.model.patterns.command import CommandHistory, CommandHistoryRegistry, MoveTaskCommand
from app.model.patterns.state import TaskLifecycle
from app.views.task import TaskMove, TaskMoveResult
from app.model.services.task_service import AbstractTaskService

TODO, DOING, REVIEW, DONE = 1, 2, 3, 4  # column_id
COLUMN_STATUS = {
    TODO: TaskStatus.TODO,
    DOING: TaskStatus.IN_PROGRESS,
    REVIEW: TaskStatus.REVIEW,
    DONE: TaskStatus.DONE,
}


class FakeBoard(AbstractTaskService):
    """Receiver giả: board trong bộ nhớ; chuyển trạng thái vẫn qua TaskLifecycle (State)."""

    def __init__(self) -> None:
        self.columns: dict[int, list[Task]] = {c: [] for c in COLUMN_STATUS}
        self.calls = 0

    def add(self, task_id: int, column: int = TODO) -> None:
        self.columns[column].append(Task(id=task_id, title=f"T{task_id}", status=COLUMN_STATUS[column]))

    def ids(self, column: int) -> list[int]:
        return [t.id for t in self.columns[column]]

    def locate(self, task_id: int) -> tuple[int, int, Task]:
        for column, tasks in self.columns.items():
            for index, task in enumerate(tasks):
                if task.id == task_id:
                    return column, index, task
        raise NotFoundError("Không tìm thấy task")

    def remove(self, task_id: int) -> None:
        column, index, _ = self.locate(task_id)
        del self.columns[column][index]

    async def move_task(self, task_id: int, data: TaskMove) -> TaskMoveResult:
        self.calls += 1
        column, index, task = self.locate(task_id)
        from_status = task.status
        TaskLifecycle(task).transition_to(COLUMN_STATUS[data.column_id])
        self.columns[column].pop(index)
        target = self.columns[data.column_id]
        new_index = min(data.position, len(target))
        target.insert(new_index, task)
        return TaskMoveResult(
            task_id=task_id, from_column_id=column, from_position=index, from_status=from_status,
            to_column_id=data.column_id, to_position=new_index, to_status=task.status,
        )

    async def change_status(self, task_id: int, status: TaskStatus) -> TaskMoveResult:
        column = next(c for c, s in COLUMN_STATUS.items() if s == status)
        return await self.move_task(task_id, TaskMove(column_id=column, position=10_000))

    async def _unused(self, *args: Any, **kwargs: Any) -> NoReturn:
        raise NotImplementedError

    get_board = create_task = get_task = update_task = delete_task = _unused  # type: ignore[assignment]
    list_comments = add_comment = _unused  # type: ignore[assignment]


@pytest.fixture
def board() -> FakeBoard:
    fake = FakeBoard()
    for task_id in (1, 2, 3):
        fake.add(task_id)
    return fake


async def test_execute_then_undo_restores_column_and_position(board: FakeBoard) -> None:
    history = CommandHistory()
    await history.execute(MoveTaskCommand.to_column(2, DOING, 0), board)
    assert board.ids(TODO) == [1, 3] and board.ids(DOING) == [2]

    command, result = await history.undo(board)
    assert board.ids(TODO) == [1, 2, 3] and board.ids(DOING) == []
    assert result.to_status == TaskStatus.TODO
    assert command.description == "Chuyển task #2 từ To Do sang In Progress"
    assert history.can_redo and not history.can_undo


async def test_redo_reapplies_command(board: FakeBoard) -> None:
    history = CommandHistory()
    await history.execute(MoveTaskCommand.to_column(1, DOING, 0), board)
    await history.undo(board)
    await history.redo(board)

    assert board.ids(DOING) == [1]
    assert history.can_undo and not history.can_redo


async def test_reorder_within_column_is_undoable(board: FakeBoard) -> None:
    history = CommandHistory()
    await history.execute(MoveTaskCommand.to_column(3, TODO, 0), board)
    assert board.ids(TODO) == [3, 1, 2]

    await history.undo(board)
    assert board.ids(TODO) == [1, 2, 3]


async def test_undo_is_lifo_over_multiple_steps(board: FakeBoard) -> None:
    history = CommandHistory()
    for target in (DOING, REVIEW, DONE):
        await history.execute(MoveTaskCommand.to_column(1, target, 0), board)
    assert board.ids(DONE) == [1]

    for expected_column in (REVIEW, DOING, TODO):
        await history.undo(board)
        assert board.locate(1)[0] == expected_column
    assert board.ids(TODO) == [1, 2, 3]


async def test_new_command_clears_redo_stack(board: FakeBoard) -> None:
    history = CommandHistory()
    await history.execute(MoveTaskCommand.to_column(1, DOING, 0), board)
    await history.undo(board)
    await history.execute(MoveTaskCommand.to_column(2, DOING, 0), board)

    assert not history.can_redo
    with pytest.raises(NothingToUndoError):
        await history.redo(board)


async def test_empty_history_raises() -> None:
    history = CommandHistory()
    with pytest.raises(NothingToUndoError):
        await history.undo(FakeBoard())
    with pytest.raises(NothingToUndoError):
        await history.redo(FakeBoard())


async def test_rejected_execute_is_not_recorded(board: FakeBoard) -> None:
    history = CommandHistory()
    with pytest.raises(InvalidTransitionError):
        await history.execute(MoveTaskCommand.to_column(1, DONE, 0), board)  # To Do -> Done bị State chặn
    assert not history.can_undo
    assert board.ids(TODO) == [1, 2, 3]


async def test_undo_still_respects_state_and_keeps_command(board: FakeBoard) -> None:
    """Done -> In Progress (mở lại) hợp lệ; nhưng hoàn tác sẽ là In Progress -> Done: State từ chối."""
    board.add(9, column=DONE)
    history = CommandHistory()
    await history.execute(MoveTaskCommand.to_column(9, DOING, 0), board)

    with pytest.raises(InvalidTransitionError):
        await history.undo(board)
    assert history.can_undo, "Command bị từ chối vẫn phải nằm trong lịch sử"
    assert board.ids(DOING) == [9]


async def test_undo_of_deleted_task_drops_command(board: FakeBoard) -> None:
    history = CommandHistory()
    await history.execute(MoveTaskCommand.to_column(1, DOING, 0), board)
    board.remove(1)

    with pytest.raises(NotFoundError):
        await history.undo(board)
    assert not history.can_undo


async def test_status_command_undo_returns_to_exact_position(board: FakeBoard) -> None:
    history = CommandHistory()
    await history.execute(MoveTaskCommand.to_status(2, TaskStatus.IN_PROGRESS), board)
    await history.undo(board)
    assert board.ids(TODO) == [1, 2, 3]


async def test_history_limit_discards_oldest(board: FakeBoard) -> None:
    history = CommandHistory(limit=2)
    for task_id in (1, 2, 3):
        await history.execute(MoveTaskCommand.to_column(task_id, DOING, 0), board)

    await history.undo(board)
    await history.undo(board)
    with pytest.raises(NothingToUndoError):
        await history.undo(board)
    assert board.ids(DOING) == [1]  # lệnh đầu tiên đã bị đẩy khỏi lịch sử


async def test_registry_keeps_separate_history_per_user(board: FakeBoard) -> None:
    registry = CommandHistoryRegistry(limit=10)
    await registry.for_user(1).execute(MoveTaskCommand.to_column(1, DOING, 0), board)

    assert registry.for_user(1) is registry.for_user(1)
    assert registry.for_user(1).can_undo
    assert not registry.for_user(2).can_undo
    with pytest.raises(NothingToUndoError):
        await registry.for_user(2).undo(board)


def test_command_requires_exactly_one_target() -> None:
    with pytest.raises(ValueError):
        MoveTaskCommand(1)
    with pytest.raises(ValueError):
        MoveTaskCommand(1, column_id=2, status=TaskStatus.DONE)
