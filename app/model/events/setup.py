"""Lắp ráp EventBus: tạo bus, các kênh thông báo (Strategy) và đăng ký các handler (Observer)."""

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.core.connection_manager import ConnectionManager
from app.model.events.handlers import ActivityLogHandler, NotificationHandler
from app.model.patterns.observer import EventBus
from app.model.patterns.strategy import InAppChannel, NotificationDispatcher, build_email_channel


def build_event_bus(
    session_factory: async_sessionmaker[AsyncSession],
    connections: ConnectionManager,
    settings: Settings,
) -> EventBus:
    bus = EventBus()
    dispatcher = NotificationDispatcher([InAppChannel(connections), build_email_channel(settings)])
    NotificationHandler(session_factory, dispatcher).register(bus)
    ActivityLogHandler(session_factory).register(bus)
    return bus
