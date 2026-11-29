"""Observer tích hợp DB: NotificationHandler & ActivityLogHandler phản ứng với domain event."""

from dataclasses import dataclass

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.model.events.domain_events import (
    CommentAdded,
    MemberAdded,
    TaskAssigned,
    TaskCreated,
    TaskStatusChanged,
)
from app.model.events.handlers import ActivityLogHandler, NotificationHandler
from app.model.entities import (
    ActivityLog,
    Notification,
    NotificationType,
    Project,
    ProjectRole,
    Task,
    TaskStatus,
    TaskType,
    User,
)
from app.model.patterns.observer import EventBus
from app.model.patterns.strategy import NotificationChannel, NotificationDispatcher, NotificationMessage


class RecordingChannel(NotificationChannel):
    """Strategy giả để quan sát những gì handler gửi đi."""

    name = "recording"

    def __init__(self) -> None:
        self.sent: list[NotificationMessage] = []

    async def send(self, message: NotificationMessage) -> None:
        self.sent.append(message)


@dataclass
class World:
    bus: EventBus
    channel: RecordingChannel
    factory: async_sessionmaker[AsyncSession]
    owner: User
    member: User
    reviewer: User
    project: Project
    task: Task

    async def notifications(self) -> list[Notification]:
        async with self.factory() as session:
            return list((await session.scalars(select(Notification).order_by(Notification.id))).all())

    async def logs(self) -> list[ActivityLog]:
        async with self.factory() as session:
            return list((await session.scalars(select(ActivityLog).order_by(ActivityLog.id))).all())


@pytest.fixture
async def world(session: AsyncSession, session_factory: async_sessionmaker[AsyncSession]) -> World:
    owner = User(email="owner@example.com", full_name="Chủ dự án", hashed_password="x")
    member = User(email="member@example.com", full_name="Thành viên", hashed_password="x")
    reviewer = User(email="reviewer@example.com", full_name="Reviewer", hashed_password="x")
    session.add_all([owner, member, reviewer])
    await session.flush()
    project = Project(name="P", owner_id=owner.id)
    session.add(project)
    await session.flush()
    task = Task(project_id=project.id, title="Login", status=TaskStatus.TODO, position=0,
                creator_id=owner.id, assignee_id=member.id)
    session.add(task)
    await session.commit()

    bus, channel = EventBus(), RecordingChannel()
    NotificationHandler(session_factory, NotificationDispatcher([channel])).register(bus)
    ActivityLogHandler(session_factory).register(bus)
    return World(bus, channel, session_factory, owner, member, reviewer, project, task)


async def test_task_assigned_notifies_assignee(world: World) -> None:
    await world.bus.publish(
        TaskAssigned(project_id=world.project.id, actor_id=world.owner.id,
                     task_id=world.task.id, title="Login", assignee_id=world.member.id)
    )

    [notification] = await world.notifications()
    assert notification.user_id == world.member.id
    assert notification.type == NotificationType.TASK_ASSIGNED
    assert notification.task_id == world.task.id
    assert notification.message == 'Chủ dự án đã giao cho bạn task "Login"'
    assert notification.is_read is False

    [sent] = world.channel.sent
    assert (sent.recipient_id, sent.recipient_email) == (world.member.id, "member@example.com")
    assert sent.notification.id == notification.id


async def test_actor_does_not_notify_themself(world: World) -> None:
    await world.bus.publish(
        TaskAssigned(project_id=world.project.id, actor_id=world.member.id,
                     task_id=world.task.id, title="Login", assignee_id=world.member.id)
    )
    assert await world.notifications() == []
    assert world.channel.sent == []


async def test_status_change_notifies_assignee_and_creator_except_actor(world: World) -> None:
    await world.bus.publish(
        TaskStatusChanged(project_id=world.project.id, actor_id=world.reviewer.id,
                          task_id=world.task.id, title="Login",
                          from_status=TaskStatus.REVIEW, to_status=TaskStatus.DONE,
                          assignee_id=world.member.id, creator_id=world.owner.id)
    )
    notifications = await world.notifications()
    assert sorted(n.user_id for n in notifications) == sorted([world.member.id, world.owner.id])
    assert notifications[0].message == 'Reviewer đã chuyển "Login" từ Review sang Done'

    # actor chính là creator -> chỉ assignee nhận
    await world.bus.publish(
        TaskStatusChanged(project_id=world.project.id, actor_id=world.owner.id,
                          task_id=world.task.id, title="Login",
                          from_status=TaskStatus.DONE, to_status=TaskStatus.REVIEW,
                          assignee_id=world.member.id, creator_id=world.owner.id)
    )
    assert len(await world.notifications()) == 3


async def test_comment_added_notifies_task_people(world: World) -> None:
    await world.bus.publish(
        CommentAdded(project_id=world.project.id, actor_id=world.reviewer.id, comment_id=1,
                     task_id=world.task.id, task_title="Login", preview="Cần sửa lại",
                     assignee_id=world.member.id, creator_id=world.owner.id)
    )
    notifications = await world.notifications()
    assert {n.type for n in notifications} == {NotificationType.COMMENT_ADDED}
    assert len(notifications) == 2


async def test_member_added_notifies_new_member(world: World) -> None:
    await world.bus.publish(
        MemberAdded(project_id=world.project.id, actor_id=world.owner.id, user_id=world.reviewer.id,
                    role=ProjectRole.MANAGER, project_name="P")
    )
    [notification] = await world.notifications()
    assert notification.user_id == world.reviewer.id
    assert notification.task_id is None
    assert "vai trò Quản lý" in notification.message


async def test_activity_log_handler_records_every_event(world: World) -> None:
    await world.bus.publish_all(
        [
            TaskCreated(project_id=world.project.id, actor_id=world.owner.id, task_id=world.task.id,
                        title="Login", task_type=TaskType.FEATURE),
            TaskAssigned(project_id=world.project.id, actor_id=world.owner.id, task_id=world.task.id,
                         title="Login", assignee_id=world.member.id),
        ]
    )
    logs = await world.logs()
    assert [(log.action, log.entity_type, log.entity_id, log.actor_id) for log in logs] == [
        ("task.created", "task", world.task.id, world.owner.id),
        ("task.assigned", "task", world.task.id, world.owner.id),
    ]
    assert logs[0].details == {"task_id": world.task.id, "title": "Login", "task_type": "feature", "parent_id": None}


async def test_failing_channel_does_not_lose_persisted_notification(
    world: World, session_factory: async_sessionmaker[AsyncSession]
) -> None:
    class BrokenChannel(NotificationChannel):
        name = "broken"

        async def send(self, message: NotificationMessage) -> None:
            raise ConnectionError("smtp down")

    bus = EventBus()
    NotificationHandler(session_factory, NotificationDispatcher([BrokenChannel(), world.channel])).register(bus)
    await bus.publish(
        TaskAssigned(project_id=world.project.id, actor_id=world.owner.id,
                     task_id=world.task.id, title="Login", assignee_id=world.member.id)
    )
    assert len(await world.notifications()) == 1
    assert len(world.channel.sent) == 1  # kênh khác vẫn nhận được
