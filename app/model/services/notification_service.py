from app.core.exceptions import NotFoundError
from app.model.entities import Notification
from app.model.repositories.notification_repository import NotificationRepository
from app.model.repositories.unit_of_work import UnitOfWork
from app.views.notification import NotificationList, NotificationRead


class NotificationService:
    """Đọc / đánh dấu đã đọc thông báo của CHÍNH người dùng hiện tại."""

    def __init__(self, repo: NotificationRepository, uow: UnitOfWork, user_id: int) -> None:
        self.repo = repo
        self.uow = uow
        self.user_id = user_id

    async def list(self, *, unread_only: bool = False, limit: int = 50) -> NotificationList:
        items = await self.repo.list_for_user(self.user_id, unread_only=unread_only, limit=limit)
        return NotificationList(
            items=[NotificationRead.model_validate(n) for n in items],
            unread_count=await self.repo.count_unread(self.user_id),
        )

    async def mark_read(self, notification_id: int) -> Notification:
        # Lọc theo user_id: thông báo của người khác coi như không tồn tại (404, không lộ thông tin)
        notification = await self.repo.get_for_user(notification_id, self.user_id)
        if notification is None:
            raise NotFoundError("Không tìm thấy thông báo")
        if not notification.is_read:
            notification.is_read = True
            await self.uow.commit()
        return notification

    async def mark_all_read(self) -> int:
        updated = await self.repo.mark_all_read(self.user_id)
        await self.uow.commit()
        return updated
