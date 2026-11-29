"""
Pattern: Strategy — kênh gửi thông báo
- Strategy: NotificationChannel — interface `send(message)` + `supports(type)`.
- Concrete Strategy: InAppChannel (đẩy WebSocket), ConsoleEmailChannel (email giả lập, ghi log),
  SmtpEmailChannel (email thật qua SMTP).
- Context: NotificationDispatcher — giữ danh sách strategy, gửi qua mọi kênh hỗ trợ loại thông báo đó.
Lý do dùng: NotificationHandler chỉ quyết định "gửi gì cho ai", còn "gửi bằng cách nào" là strategy
có thể thay/thêm (Slack, push mobile...) mà không sửa handler. Chọn email thật hay giả lập theo .env.
"""

import asyncio
import logging
import smtplib
from abc import ABC, abstractmethod
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from email.message import EmailMessage
from typing import ClassVar

from app.core.config import Settings
from app.core.connection_manager import ConnectionManager
from app.model.entities import NotificationType
from app.views.notification import NotificationRead

logger = logging.getLogger(__name__)

# Loại thông báo quan trọng đủ để gửi email (các loại khác chỉ hiện trong ứng dụng)
DEFAULT_EMAIL_TYPES: frozenset[NotificationType] = frozenset(
    {NotificationType.TASK_ASSIGNED, NotificationType.MEMBER_ADDED, NotificationType.DEADLINE_SOON}
)


@dataclass(frozen=True)
class NotificationMessage:
    """Dữ liệu một thông báo cần gửi tới một người nhận."""

    recipient_id: int
    recipient_email: str
    recipient_name: str
    notification: NotificationRead


class NotificationChannel(ABC):
    """Strategy: một cách gửi thông báo."""

    name: ClassVar[str]

    def supports(self, notification_type: NotificationType) -> bool:
        return True

    @abstractmethod
    async def send(self, message: NotificationMessage) -> None: ...


class InAppChannel(NotificationChannel):
    """Đẩy thông báo realtime tới mọi tab/thiết bị đang mở của người nhận qua WebSocket."""

    name = "in_app"

    def __init__(self, connections: ConnectionManager) -> None:
        self._connections = connections

    async def send(self, message: NotificationMessage) -> None:
        await self._connections.send_to_user(
            message.recipient_id,
            {"type": "notification", "data": message.notification.model_dump(mode="json")},
        )


class _EmailChannel(NotificationChannel, ABC):
    """Phần chung của các kênh email: lọc loại thông báo, dựng nội dung."""

    def __init__(self, types: Iterable[NotificationType] = DEFAULT_EMAIL_TYPES) -> None:
        self._types = frozenset(types)

    def supports(self, notification_type: NotificationType) -> bool:
        return notification_type in self._types

    @staticmethod
    def build_email(message: NotificationMessage, sender: str) -> EmailMessage:
        email = EmailMessage()
        email["From"] = sender
        email["To"] = message.recipient_email
        email["Subject"] = f"[Kanban] {message.notification.title}"
        email.set_content(f"Chào {message.recipient_name},\n\n{message.notification.message}\n")
        return email


class ConsoleEmailChannel(_EmailChannel):
    """Email giả lập cho môi trường dev: chỉ ghi ra log."""

    name = "email_console"

    def __init__(self, types: Iterable[NotificationType] = DEFAULT_EMAIL_TYPES) -> None:
        super().__init__(types)
        self.outbox: list[EmailMessage] = []  # giữ lại để kiểm tra/test

    async def send(self, message: NotificationMessage) -> None:
        email = self.build_email(message, sender="no-reply@kanban.local")
        self.outbox.append(email)
        logger.info("[EMAIL] To=%s Subject=%s", email["To"], email["Subject"])


class SmtpEmailChannel(_EmailChannel):
    """Email thật qua SMTP; smtplib là blocking nên chạy trong thread riêng."""

    name = "email_smtp"

    def __init__(
        self,
        settings: Settings,
        types: Iterable[NotificationType] = DEFAULT_EMAIL_TYPES,
        smtp_class: type[smtplib.SMTP] = smtplib.SMTP,
    ) -> None:
        super().__init__(types)
        self._settings = settings
        self._smtp_class = smtp_class

    async def send(self, message: NotificationMessage) -> None:
        email = self.build_email(message, sender=self._settings.smtp_from)
        await asyncio.to_thread(self._send_sync, email)

    def _send_sync(self, email: EmailMessage) -> None:
        s = self._settings
        with self._smtp_class(s.smtp_host, s.smtp_port, timeout=10) as smtp:
            if s.smtp_use_tls:
                smtp.starttls()
            if s.smtp_user:
                smtp.login(s.smtp_user, s.smtp_password)
            smtp.send_message(email)


def build_email_channel(settings: Settings) -> NotificationChannel:
    """Chọn strategy email theo cấu hình: có SMTP_HOST -> gửi thật, không -> giả lập."""
    return SmtpEmailChannel(settings) if settings.smtp_host else ConsoleEmailChannel()


class NotificationDispatcher:
    """Context của Strategy: gửi thông báo qua mọi kênh hỗ trợ; lỗi một kênh không chặn kênh khác."""

    def __init__(self, channels: Sequence[NotificationChannel]) -> None:
        self._channels = list(channels)

    @property
    def channels(self) -> list[NotificationChannel]:
        return list(self._channels)

    async def dispatch(self, message: NotificationMessage) -> list[str]:
        """Trả về tên các kênh đã gửi thành công."""
        delivered: list[str] = []
        for channel in self._channels:
            if not channel.supports(message.notification.type):
                continue
            try:
                await channel.send(message)
                delivered.append(channel.name)
            except Exception:
                logger.exception("Kênh %s gửi thông báo thất bại", channel.name)
        return delivered
