"""Unit test Strategy: các kênh gửi thông báo và NotificationDispatcher (Context)."""

from datetime import datetime, timezone
from email.message import EmailMessage
from typing import Any

from app.core.config import Settings
from app.core.connection_manager import ConnectionManager
from app.model.entities import NotificationType
from app.model.patterns.strategy import (
    ConsoleEmailChannel,
    InAppChannel,
    NotificationChannel,
    NotificationDispatcher,
    NotificationMessage,
    SmtpEmailChannel,
    build_email_channel,
)
from app.views.notification import NotificationRead


class FakeWebSocket:
    def __init__(self, broken: bool = False) -> None:
        self.sent: list[Any] = []
        self.broken = broken

    async def accept(self) -> None: ...

    async def send_json(self, data: Any) -> None:
        if self.broken:
            raise RuntimeError("socket closed")
        self.sent.append(data)


def _message(notification_type: NotificationType, recipient_id: int = 7) -> NotificationMessage:
    return NotificationMessage(
        recipient_id=recipient_id,
        recipient_email="an@example.com",
        recipient_name="An",
        notification=NotificationRead(
            id=1, type=notification_type, title="Tiêu đề", message="Nội dung",
            project_id=1, task_id=2, is_read=False, created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        ),
    )


def _settings(**overrides: Any) -> Settings:
    return Settings(jwt_secret_key="x" * 32, **overrides)


async def test_in_app_channel_pushes_to_every_connection_of_user() -> None:
    manager = ConnectionManager()
    tab1, tab2, other_user = FakeWebSocket(), FakeWebSocket(), FakeWebSocket()
    await manager.connect(7, tab1)
    await manager.connect(7, tab2)
    await manager.connect(8, other_user)

    await InAppChannel(manager).send(_message(NotificationType.STATUS_CHANGED))

    assert tab1.sent == tab2.sent
    assert tab1.sent[0]["type"] == "notification"
    assert tab1.sent[0]["data"]["type"] == "status_changed"
    assert other_user.sent == []


async def test_connection_manager_drops_broken_sockets() -> None:
    manager = ConnectionManager()
    good, broken = FakeWebSocket(), FakeWebSocket(broken=True)
    await manager.connect(7, good)
    await manager.connect(7, broken)

    assert await manager.send_to_user(7, {"x": 1}) == 1
    assert manager.connection_count(7) == 1


async def test_dispatcher_selects_channels_by_notification_type() -> None:
    manager = ConnectionManager()
    socket = FakeWebSocket()
    await manager.connect(7, socket)
    email = ConsoleEmailChannel()
    dispatcher = NotificationDispatcher([InAppChannel(manager), email])

    # Giao việc: quan trọng -> cả in-app lẫn email
    assert await dispatcher.dispatch(_message(NotificationType.TASK_ASSIGNED)) == ["in_app", "email_console"]
    # Bình luận: chỉ in-app
    assert await dispatcher.dispatch(_message(NotificationType.COMMENT_ADDED)) == ["in_app"]

    assert len(socket.sent) == 2
    [mail] = email.outbox
    assert mail["To"] == "an@example.com"
    assert mail["Subject"] == "[Kanban] Tiêu đề"
    assert "Chào An" in mail.get_content()


async def test_dispatcher_continues_when_a_channel_fails() -> None:
    class Broken(NotificationChannel):
        name = "broken"

        async def send(self, message: NotificationMessage) -> None:
            raise RuntimeError("down")

    email = ConsoleEmailChannel()
    delivered = await NotificationDispatcher([Broken(), email]).dispatch(_message(NotificationType.TASK_ASSIGNED))
    assert delivered == ["email_console"]


def test_email_strategy_chosen_from_settings() -> None:
    assert isinstance(build_email_channel(_settings(smtp_host="")), ConsoleEmailChannel)
    assert isinstance(build_email_channel(_settings(smtp_host="smtp.example.com")), SmtpEmailChannel)


async def test_smtp_channel_uses_configured_server() -> None:
    calls: list[tuple[str, Any]] = []

    class FakeSMTP:
        def __init__(self, host: str, port: int, timeout: int) -> None:
            calls.append(("connect", (host, port)))

        def __enter__(self) -> "FakeSMTP":
            return self

        def __exit__(self, *args: object) -> None: ...

        def starttls(self) -> None:
            calls.append(("starttls", None))

        def login(self, user: str, password: str) -> None:
            calls.append(("login", user))

        def send_message(self, message: EmailMessage) -> None:
            calls.append(("send", message["To"]))

    settings = _settings(smtp_host="smtp.example.com", smtp_port=2525, smtp_user="bot", smtp_password="pw")
    channel = SmtpEmailChannel(settings, smtp_class=FakeSMTP)  # type: ignore[arg-type]
    await channel.send(_message(NotificationType.TASK_ASSIGNED))

    assert calls == [
        ("connect", ("smtp.example.com", 2525)),
        ("starttls", None),
        ("login", "bot"),
        ("send", "an@example.com"),
    ]
