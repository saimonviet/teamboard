"""Nhắc việc sắp đến hạn: publisher mới của Observer, tái dùng NotificationHandler + kênh gửi (Strategy)."""

import asyncio
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.model.events.handlers import ActivityLogHandler, NotificationHandler
from app.model.entities import (
    ActivityLog,
    Notification,
    NotificationType,
    Project,
    ProjectMember,
    ProjectRole,
    Task,
    TaskStatus,
    User,
)
from app.model.patterns.factory import TaskFactory
from app.model.patterns.observer import EventBus
from app.model.patterns.strategy import ConsoleEmailChannel, NotificationChannel, NotificationDispatcher, NotificationMessage
from app.model.repositories.board_repository import BoardRepository
from app.model.repositories.comment_repository import CommentRepository
from app.model.repositories.member_repository import ProjectMemberRepository
from app.model.repositories.task_repository import TaskRepository
from app.model.repositories.unit_of_work import UnitOfWork
from app.views.task import TaskUpdate
from app.model.services.deadline_reminder import DeadlineReminderScheduler, DeadlineReminderService
from app.model.services.task_service import TaskService

NOW = datetime(2026, 5, 20, 9, 0, tzinfo=timezone.utc)


class RecordingChannel(NotificationChannel):
    name = "recording"

    def __init__(self) -> None:
        self.sent: list[NotificationMessage] = []

    async def send(self, message: NotificationMessage) -> None:
        self.sent.append(message)


@dataclass
class World:
    factory: async_sessionmaker[AsyncSession]
    bus: EventBus
    channel: RecordingChannel
    email: ConsoleEmailChannel
    alice: User
    bob: User
    task_ids: dict[str, int]

    async def run(self, now: datetime = NOW) -> int:
        async with self.factory() as session:
            service = DeadlineReminderService(
                TaskRepository(session), UnitOfWork(session), self.bus, clock=lambda: now
            )
            return await service.run_once()

    async def notifications(self) -> list[Notification]:
        async with self.factory() as session:
            return list((await session.scalars(select(Notification).order_by(Notification.id))).all())


@pytest.fixture
async def world(session: AsyncSession, session_factory: async_sessionmaker[AsyncSession]) -> World:
    owner = User(email="owner@example.com", full_name="Owner", hashed_password="x")
    alice = User(email="alice@example.com", full_name="Alice", hashed_password="x")
    bob = User(email="bob@example.com", full_name="Bob", hashed_password="x")
    session.add_all([owner, alice, bob])
    await session.flush()
    project = Project(name="P", owner_id=owner.id)
    session.add(project)
    await session.flush()
    session.add_all(
        [ProjectMember(project_id=project.id, user_id=u.id, role=ProjectRole.MEMBER) for u in (alice, bob)]
    )

    def task(title: str, hours: float, status: TaskStatus = TaskStatus.TODO, assignee: User | None = alice) -> Task:
        return Task(
            project_id=project.id, title=title, status=status, position=0,
            deadline=NOW + timedelta(hours=hours), assignee_id=assignee.id if assignee else None,
        )

    tasks = {
        "due": task("Nộp báo cáo", 2),  # được nhắc
        "far": task("Còn xa", 30),  # ngoài cửa sổ 24h
        "overdue": task("Đã trễ", -1),  # đã qua hạn: không phải "sắp đến hạn"
        "done": task("Đã xong", 2, status=TaskStatus.DONE),
        "unassigned": task("Chưa giao", 2, assignee=None),
    }
    session.add_all(tasks.values())
    await session.commit()

    bus, channel, email = EventBus(), RecordingChannel(), ConsoleEmailChannel()
    NotificationHandler(session_factory, NotificationDispatcher([channel, email])).register(bus)
    ActivityLogHandler(session_factory).register(bus)
    return World(session_factory, bus, channel, email, alice, bob, {k: t.id for k, t in tasks.items()})


async def test_reminds_only_tasks_due_within_window(world: World) -> None:
    assert await world.run() == 1

    [notification] = await world.notifications()
    assert notification.user_id == world.alice.id
    assert notification.type == NotificationType.DEADLINE_SOON
    assert notification.task_id == world.task_ids["due"]
    assert notification.message == 'Task "Nộp báo cáo" sẽ đến hạn trong khoảng 2 giờ nữa'

    # Kênh in-app (giả) và email (DEADLINE_SOON là loại gửi email) đều nhận
    assert [m.recipient_id for m in world.channel.sent] == [world.alice.id]
    assert [mail["To"] for mail in world.email.outbox] == ["alice@example.com"]

    async with world.factory() as session:
        [log] = (await session.scalars(select(ActivityLog))).all()
    assert (log.action, log.actor_id, log.entity_id) == ("task.deadline_soon", None, world.task_ids["due"])
    assert log.details is not None and log.details["hours_left"] == 2


async def test_does_not_remind_twice_for_same_deadline(world: World) -> None:
    assert await world.run() == 1
    assert await world.run() == 0
    assert await world.run(NOW + timedelta(hours=1)) == 0
    assert len(await world.notifications()) == 1


async def test_changed_deadline_is_reminded_again(world: World) -> None:
    await world.run()
    async with world.factory() as session:
        task = await session.get(Task, world.task_ids["due"])
        assert task is not None
        task.deadline = NOW + timedelta(hours=5)
        await session.commit()

    assert await world.run() == 1
    latest = (await world.notifications())[-1]
    assert latest.message.endswith("khoảng 5 giờ nữa")


async def test_reassigned_task_reminds_new_assignee(world: World) -> None:
    await world.run()
    async with world.factory() as session:
        service = TaskService(
            TaskRepository(session), BoardRepository(session), ProjectMemberRepository(session),
            CommentRepository(session), UnitOfWork(session), TaskFactory(),
        )
        await service.update_task(world.task_ids["due"], TaskUpdate(assignee_id=world.bob.id))

    assert await world.run() == 1
    assert (await world.notifications())[-1].user_id == world.bob.id


async def test_task_entering_window_later_is_reminded_then(world: World) -> None:
    await world.run()  # lúc NOW: task "far" (30h) chưa nằm trong cửa sổ
    assert await world.run(NOW + timedelta(hours=7)) == 1  # còn 23h -> nhắc
    latest = (await world.notifications())[-1]
    assert latest.task_id == world.task_ids["far"]
    assert latest.message.endswith("khoảng 23 giờ nữa")


async def test_hours_left_rounds_up(world: World) -> None:
    assert await world.run(NOW + timedelta(minutes=30)) == 1  # còn 1h30 -> "khoảng 2 giờ"
    assert (await world.notifications())[0].message.endswith("khoảng 2 giờ nữa")


async def test_scheduler_runs_in_background_and_stops(world: World) -> None:
    scheduler = DeadlineReminderScheduler(
        world.factory, world.bus, interval_seconds=0.05, window_hours=24, clock=lambda: NOW
    )
    scheduler.start()
    assert scheduler.running
    for _ in range(60):  # tối đa ~3 giây
        if await world.notifications():
            break
        await asyncio.sleep(0.05)
    await scheduler.stop()

    assert not scheduler.running
    assert len(await world.notifications()) == 1  # chạy nhiều vòng nhưng không nhắc trùng


async def test_scheduler_disabled_when_interval_not_positive(world: World) -> None:
    scheduler = DeadlineReminderScheduler(world.factory, world.bus, interval_seconds=0, window_hours=24)
    scheduler.start()
    assert not scheduler.running
    await scheduler.stop()  # gọi stop khi chưa chạy cũng an toàn


async def test_scheduler_survives_a_failing_run(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    scheduler = DeadlineReminderScheduler(
        world.factory, world.bus, interval_seconds=0.02, window_hours=24, clock=lambda: NOW
    )
    calls = 0
    original = scheduler.run_once

    async def flaky() -> int:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise RuntimeError("DB tạm thời lỗi")
        return await original()

    monkeypatch.setattr(scheduler, "run_once", flaky)
    scheduler.start()
    for _ in range(100):
        if await world.notifications():
            break
        await asyncio.sleep(0.02)
    await scheduler.stop()
    assert calls >= 2
    assert len(await world.notifications()) == 1
