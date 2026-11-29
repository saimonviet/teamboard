"""
Pattern: Observer — NotificationHandler là một Observer của EventBus.
Nhận domain event -> xác định người nhận -> lưu Notification vào DB -> giao cho NotificationDispatcher
(Strategy) gửi qua các kênh (in-app WebSocket, email).
Người thực hiện hành động (actor) không tự nhận thông báo về hành động của chính mình.
"""

from collections.abc import Callable, Iterable

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.model.events.domain_events import (
    CommentAdded,
    DeadlineApproaching,
    DomainEvent,
    MemberAdded,
    TaskAssigned,
    TaskStatusChanged,
)
from app.model.entities import Notification, NotificationType, User
from app.model.entities.enums import PROJECT_ROLE_LABELS, TASK_STATUS_LABELS
from app.model.patterns.observer import EventBus
from app.model.patterns.strategy import NotificationDispatcher, NotificationMessage
from app.model.repositories.notification_repository import NotificationRepository
from app.model.repositories.user_repository import UserRepository
from app.views.notification import NotificationRead


class NotificationHandler:
    """Observer: biến domain event thành thông báo cho đúng người."""

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        dispatcher: NotificationDispatcher,
    ) -> None:
        self._session_factory = session_factory
        self._dispatcher = dispatcher

    def register(self, bus: EventBus) -> None:
        bus.subscribe(TaskAssigned, self.on_task_assigned)
        bus.subscribe(TaskStatusChanged, self.on_task_status_changed)
        bus.subscribe(CommentAdded, self.on_comment_added)
        bus.subscribe(MemberAdded, self.on_member_added)
        bus.subscribe(DeadlineApproaching, self.on_deadline_approaching)

    # ---------- Từng loại event ----------
    async def on_task_assigned(self, event: TaskAssigned) -> None:
        await self._notify(
            event,
            recipients=[event.assignee_id],
            notification_type=NotificationType.TASK_ASSIGNED,
            title="Bạn được giao việc",
            build_message=lambda actor: f'{actor} đã giao cho bạn task "{event.title}"',
            task_id=event.task_id,
        )

    async def on_task_status_changed(self, event: TaskStatusChanged) -> None:
        old, new = TASK_STATUS_LABELS[event.from_status], TASK_STATUS_LABELS[event.to_status]
        await self._notify(
            event,
            recipients=[event.assignee_id, event.creator_id],
            notification_type=NotificationType.STATUS_CHANGED,
            title="Task đổi trạng thái",
            build_message=lambda actor: f'{actor} đã chuyển "{event.title}" từ {old} sang {new}',
            task_id=event.task_id,
        )

    async def on_comment_added(self, event: CommentAdded) -> None:
        await self._notify(
            event,
            recipients=[event.assignee_id, event.creator_id],
            notification_type=NotificationType.COMMENT_ADDED,
            title="Bình luận mới",
            build_message=lambda actor: f'{actor} bình luận trong "{event.task_title}": {event.preview}',
            task_id=event.task_id,
        )

    async def on_member_added(self, event: MemberAdded) -> None:
        await self._notify(
            event,
            recipients=[event.user_id],
            notification_type=NotificationType.MEMBER_ADDED,
            title="Bạn được thêm vào dự án",
            build_message=lambda actor: (
                f'{actor} đã thêm bạn vào dự án "{event.project_name}" với vai trò {PROJECT_ROLE_LABELS[event.role]}'
            ),
            task_id=None,
        )

    async def on_deadline_approaching(self, event: DeadlineApproaching) -> None:
        await self._notify(
            event,
            recipients=[event.assignee_id],
            notification_type=NotificationType.DEADLINE_SOON,
            title="Sắp đến hạn",
            build_message=lambda _actor: (
                f'Task "{event.title}" sẽ đến hạn trong khoảng {event.hours_left} giờ nữa'
            ),
            task_id=event.task_id,
        )

    # ---------- Phần chung ----------
    async def _notify(
        self,
        event: DomainEvent,
        *,
        recipients: Iterable[int | None],
        notification_type: NotificationType,
        title: str,
        build_message: Callable[[str], str],
        task_id: int | None,
    ) -> None:
        recipient_ids = sorted({uid for uid in recipients if uid is not None and uid != event.actor_id})
        if not recipient_ids:
            return

        created: list[tuple[User, Notification]] = []
        async with self._session_factory() as session:
            users = UserRepository(session)
            notifications = NotificationRepository(session)
            actor = await users.get(event.actor_id) if event.actor_id is not None else None
            message = build_message(actor.full_name if actor else "Hệ thống")

            for user_id in recipient_ids:
                user = await users.get(user_id)
                if user is None or not user.is_active:
                    continue
                notification = await notifications.add(
                    Notification(
                        user_id=user_id,
                        project_id=event.project_id,
                        task_id=task_id,
                        type=notification_type,
                        title=title,
                        message=message,
                    )
                )
                created.append((user, notification))
            await session.commit()

            messages = [
                NotificationMessage(
                    recipient_id=user.id,
                    recipient_email=user.email,
                    recipient_name=user.full_name,
                    notification=NotificationRead.model_validate(notification),
                )
                for user, notification in created
            ]

        # Gửi sau khi đã lưu DB: client nhận realtime có thể gọi API đọc lại ngay
        for item in messages:
            await self._dispatcher.dispatch(item)
