"""Strategy pattern: kênh thông báo, cách tính thống kê, cách gợi ý phân công.

Chỉ export phần kênh thông báo ở đây để tránh import vòng; thống kê và phân công
import trực tiếp từ `app.patterns.strategy.statistics` / `app.patterns.strategy.assignment`.
"""

from app.patterns.strategy.notification_channels import (
    DEFAULT_EMAIL_TYPES,
    ConsoleEmailChannel,
    InAppChannel,
    NotificationChannel,
    NotificationDispatcher,
    NotificationMessage,
    SmtpEmailChannel,
    build_email_channel,
)

__all__ = [
    "DEFAULT_EMAIL_TYPES",
    "ConsoleEmailChannel",
    "InAppChannel",
    "NotificationChannel",
    "NotificationDispatcher",
    "NotificationMessage",
    "SmtpEmailChannel",
    "build_email_channel",
]
