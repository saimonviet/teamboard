"""Unit test State pattern — thuần Python, không cần DB (Task là đối tượng transient)."""

import pytest

from app.core.exceptions import InvalidTransitionError
from app.model.entities import Task, TaskStatus
from app.model.patterns.state import (
    DoneState,
    InProgressState,
    ReviewState,
    TaskLifecycle,
    TodoState,
    get_state,
)

T, P, R, D = TaskStatus.TODO, TaskStatus.IN_PROGRESS, TaskStatus.REVIEW, TaskStatus.DONE

# Các cạnh chuyển HỢP LỆ (khác trạng thái)
VALID_TRANSITIONS: set[tuple[TaskStatus, TaskStatus]] = {
    (T, P),
    (P, T), (P, R),
    (R, P), (R, D),
    (D, R), (D, P),
}
ALL_PAIRS = [(a, b) for a in TaskStatus for b in TaskStatus if a != b]


def _task(status: TaskStatus) -> Task:
    return Task(id=1, title="t", status=status, position=0)


@pytest.mark.parametrize(("source", "target"), ALL_PAIRS)
def test_transition_matrix(source: TaskStatus, target: TaskStatus) -> None:
    task = _task(source)
    lifecycle = TaskLifecycle(task)

    if (source, target) in VALID_TRANSITIONS:
        lifecycle.transition_to(target)
        assert task.status == target
        assert lifecycle.state is get_state(target)
    else:
        with pytest.raises(InvalidTransitionError):
            lifecycle.transition_to(target)
        assert task.status == source, "Chuyển không hợp lệ thì trạng thái phải giữ nguyên"


@pytest.mark.parametrize("status", list(TaskStatus))
def test_same_status_is_noop(status: TaskStatus) -> None:
    task = _task(status)
    TaskLifecycle(task).transition_to(status)
    assert task.status == status


def test_cannot_jump_from_todo_to_done_and_error_lists_allowed_targets() -> None:
    with pytest.raises(InvalidTransitionError) as exc_info:
        TaskLifecycle(_task(T)).transition_to(D)
    assert exc_info.value.status_code == 409
    assert exc_info.value.details == {"from": "todo", "to": "done", "allowed": ["in_progress"]}


def test_happy_path_and_reopen() -> None:
    task = _task(T)
    lifecycle = TaskLifecycle(task)
    for step in (P, R, D):
        lifecycle.transition_to(step)
    assert task.status == D

    lifecycle.transition_to(R)  # mở lại để review lần nữa
    assert task.status == R


def test_done_sets_and_reopen_clears_completed_at() -> None:
    task = _task(R)
    lifecycle = TaskLifecycle(task)

    lifecycle.transition_to(D)
    assert task.completed_at is not None

    lifecycle.transition_to(P)
    assert task.completed_at is None


def test_done_requires_all_subtasks_done() -> None:
    task = _task(R)
    with pytest.raises(InvalidTransitionError) as exc_info:
        TaskLifecycle(task, subtask_statuses=[D, P, T]).transition_to(D)
    assert exc_info.value.details == {"unfinished_subtasks": 2}
    assert task.status == R and task.completed_at is None

    TaskLifecycle(task, subtask_statuses=[D, D]).transition_to(D)
    assert task.status == D


@pytest.mark.parametrize(
    ("status", "expected"),
    [(T, [P]), (P, [T, R]), (R, [P, D]), (D, [P, R])],
)
def test_allowed_next_in_workflow_order(status: TaskStatus, expected: list[TaskStatus]) -> None:
    assert TaskLifecycle(_task(status)).allowed_next() == expected


def test_each_status_maps_to_its_state_class() -> None:
    assert isinstance(get_state(T), TodoState)
    assert isinstance(get_state(P), InProgressState)
    assert isinstance(get_state(R), ReviewState)
    assert isinstance(get_state(D), DoneState)
