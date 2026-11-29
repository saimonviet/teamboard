"""Unit test Observer: EventBus (Subject) và các observer giả."""

import logging

import pytest

from app.model.events.domain_events import (
    CommentAdded,
    DomainEvent,
    TaskAssigned,
    TaskCreated,
    TaskStatusChanged,
)
from app.model.entities import TaskStatus, TaskType
from app.model.patterns.observer import EventBus


def _created(task_id: int = 1) -> TaskCreated:
    return TaskCreated(project_id=1, actor_id=1, task_id=task_id, title="T", task_type=TaskType.FEATURE)


def _assigned() -> TaskAssigned:
    return TaskAssigned(project_id=1, actor_id=1, task_id=1, title="T", assignee_id=2)


class Recorder:
    """Observer giả: ghi lại các event đã nhận."""

    def __init__(self) -> None:
        self.received: list[DomainEvent] = []

    async def __call__(self, event: DomainEvent) -> None:
        self.received.append(event)


async def test_observer_receives_only_subscribed_event_type() -> None:
    bus, recorder = EventBus(), Recorder()
    bus.subscribe(TaskCreated, recorder)

    await bus.publish(_created())
    await bus.publish(_assigned())

    assert [type(e) for e in recorder.received] == [TaskCreated]


async def test_multiple_observers_all_notified_in_order() -> None:
    bus = EventBus()
    calls: list[str] = []

    async def first(_: TaskCreated) -> None:
        calls.append("first")

    async def second(_: TaskCreated) -> None:
        calls.append("second")

    bus.subscribe(TaskCreated, first)
    bus.subscribe(TaskCreated, second)
    await bus.publish(_created())

    assert calls == ["first", "second"]


async def test_subscribing_to_base_class_receives_every_event() -> None:
    """ActivityLogHandler dùng cách này: subscribe(DomainEvent) nhận mọi event."""
    bus, everything, only_assigned = EventBus(), Recorder(), Recorder()
    bus.subscribe(DomainEvent, everything)
    bus.subscribe(TaskAssigned, only_assigned)

    await bus.publish_all([_created(), _assigned()])

    assert [type(e) for e in everything.received] == [TaskCreated, TaskAssigned]
    assert [type(e) for e in only_assigned.received] == [TaskAssigned]


async def test_same_handler_registered_twice_is_called_once() -> None:
    bus, recorder = EventBus(), Recorder()
    bus.subscribe(TaskCreated, recorder)
    bus.subscribe(TaskCreated, recorder)
    bus.subscribe(DomainEvent, recorder)  # trùng qua lớp cha

    await bus.publish(_created())
    assert len(recorder.received) == 1


async def test_unsubscribe_stops_notifications() -> None:
    bus, recorder = EventBus(), Recorder()
    bus.subscribe(TaskCreated, recorder)
    bus.unsubscribe(TaskCreated, recorder)

    await bus.publish(_created())
    assert recorder.received == []


async def test_failing_observer_is_isolated(caplog: pytest.LogCaptureFixture) -> None:
    bus, recorder = EventBus(), Recorder()

    async def broken(_: TaskCreated) -> None:
        raise RuntimeError("boom")

    bus.subscribe(TaskCreated, broken)
    bus.subscribe(TaskCreated, recorder)

    with caplog.at_level(logging.ERROR):
        await bus.publish(_created())  # không ném lỗi ra ngoài

    assert len(recorder.received) == 1
    assert "TaskCreated" in caplog.text


async def test_publish_without_subscribers_is_noop() -> None:
    await EventBus().publish(_created())


def test_event_describes_itself_for_activity_log() -> None:
    event = TaskStatusChanged(
        project_id=5,
        actor_id=2,
        task_id=9,
        title="Login",
        from_status=TaskStatus.TODO,
        to_status=TaskStatus.IN_PROGRESS,
        assignee_id=3,
    )
    assert (event.action, event.entity_type, event.entity_id) == ("task.status_changed", "task", 9)
    assert event.details() == {
        "task_id": 9,
        "title": "Login",
        "from_status": "todo",
        "to_status": "in_progress",
        "assignee_id": 3,
        "creator_id": None,
    }
    comment = CommentAdded(project_id=1, actor_id=1, comment_id=4, task_id=9, task_title="T", preview="hi")
    assert comment.entity_id == 4
