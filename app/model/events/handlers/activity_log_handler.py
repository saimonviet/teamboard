"""
Pattern: Observer — ActivityLogHandler đăng ký với lớp gốc DomainEvent nên nhận MỌI event
và ghi lại "ai làm gì, lúc nào" vào bảng activity_logs. Service không hề biết module này tồn tại.
"""

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.model.events.domain_events import DomainEvent
from app.model.entities import ActivityLog
from app.model.patterns.observer import EventBus
from app.model.repositories.activity_log_repository import ActivityLogRepository


class ActivityLogHandler:
    """Observer: ghi nhật ký hoạt động cho mọi domain event."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    def register(self, bus: EventBus) -> None:
        bus.subscribe(DomainEvent, self.handle)

    async def handle(self, event: DomainEvent) -> None:
        async with self._session_factory() as session:
            await ActivityLogRepository(session).add(
                ActivityLog(
                    project_id=event.project_id,
                    actor_id=event.actor_id,
                    action=event.action,
                    entity_type=event.entity_type,
                    entity_id=event.entity_id,
                    details=event.details(),
                    created_at=event.occurred_at,
                )
            )
            await session.commit()
