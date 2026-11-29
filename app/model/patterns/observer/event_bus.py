"""
Pattern: Observer (Publish/Subscribe nội bộ)
- Subject: EventBus — giữ danh sách observer theo loại event, `publish()` thông báo cho tất cả.
- Observer: các handler async (NotificationHandler, ActivityLogHandler...) đăng ký qua `subscribe()`.
- Event: DomainEvent và các lớp con (TaskAssigned, TaskStatusChanged, CommentAdded...).
Lý do dùng: Service chỉ "thông báo điều đã xảy ra", không biết ai quan tâm. Thêm tính năng mới
(gửi Slack, cập nhật thống kê...) = thêm handler, không sửa Service -> các module tách rời nhau.

Quy ước:
- Đăng ký theo lớp cha nhận được cả event lớp con (duyệt theo MRO) -> subscribe(DomainEvent, h) nhận mọi event.
- Lỗi trong một handler được ghi log và KHÔNG làm hỏng request hay chặn các handler khác.
"""

import logging
from collections import defaultdict
from collections.abc import Awaitable, Callable, Iterable
from typing import Any, TypeVar

from app.model.events.domain_events import DomainEvent

logger = logging.getLogger(__name__)

E = TypeVar("E", bound=DomainEvent)
EventHandler = Callable[[E], Awaitable[None]]


class EventBus:
    """Subject của Observer pattern: điều phối event tới các handler đã đăng ký."""

    def __init__(self) -> None:
        self._subscribers: dict[type[DomainEvent], list[Callable[[Any], Awaitable[None]]]] = (
            defaultdict(list)
        )

    def subscribe(self, event_type: type[E], handler: EventHandler[E]) -> None:
        if handler not in self._subscribers[event_type]:
            self._subscribers[event_type].append(handler)

    def unsubscribe(self, event_type: type[E], handler: EventHandler[E]) -> None:
        if handler in self._subscribers.get(event_type, []):
            self._subscribers[event_type].remove(handler)

    def handlers_for(self, event: DomainEvent) -> list[Callable[[Any], Awaitable[None]]]:
        """Handler của chính loại event và của mọi lớp cha (cụ thể trước, tổng quát sau)."""
        result: list[Callable[[Any], Awaitable[None]]] = []
        for event_type in type(event).__mro__:
            for handler in self._subscribers.get(event_type, []):  # type: ignore[call-overload]
                if handler not in result:
                    result.append(handler)
        return result

    async def publish(self, event: DomainEvent) -> None:
        for handler in self.handlers_for(event):
            try:
                await handler(event)
            except Exception:  # cô lập lỗi: một observer hỏng không ảnh hưởng observer khác
                logger.exception(
                    "Handler %r xử lý %s thất bại", handler, type(event).__name__
                )

    async def publish_all(self, events: Iterable[DomainEvent]) -> None:
        for event in events:
            await self.publish(event)
