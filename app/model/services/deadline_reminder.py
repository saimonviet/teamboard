"""Nhắc việc sắp đến hạn.

- DeadlineReminderService: một lượt quét — tìm task sắp đến hạn, đánh dấu đã nhắc, phát event.
- DeadlineReminderScheduler: tác vụ nền asyncio chạy service theo chu kỳ (khởi động cùng app).

Thêm tính năng này chỉ cần một PUBLISHER mới phát `DeadlineApproaching` (Observer):
NotificationHandler lưu thông báo + đẩy WebSocket, kênh email (Strategy) đã hỗ trợ sẵn loại
DEADLINE_SOON, ActivityLogHandler tự ghi nhật ký — không sửa các module đó.
"""

import asyncio
import contextlib
import logging
import math
from collections.abc import Callable
from datetime import datetime, timedelta, timezone

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.model.events.domain_events import DeadlineApproaching
from app.model.entities.base import utc_now
from app.model.patterns.observer import EventBus
from app.model.repositories.task_repository import TaskRepository
from app.model.repositories.unit_of_work import UnitOfWork

logger = logging.getLogger(__name__)


def _as_utc(value: datetime) -> datetime:
    """SQLite trả datetime không múi giờ (đã lưu theo UTC)."""
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


class DeadlineReminderService:
    """Một lượt nhắc hạn. Đánh dấu + commit TRƯỚC khi phát event (giống các service khác)."""

    def __init__(
        self,
        task_repo: TaskRepository,
        uow: UnitOfWork,
        event_bus: EventBus,
        clock: Callable[[], datetime] = utc_now,
        window: timedelta = timedelta(hours=24),
    ) -> None:
        self.tasks = task_repo
        self.uow = uow
        self.events = event_bus
        self.clock = clock
        self.window = window

    async def run_once(self) -> int:
        """Trả về số task đã được nhắc trong lượt này."""
        now = self.clock()
        due_tasks = await self.tasks.list_due_for_reminder(now, now + self.window)
        events: list[DeadlineApproaching] = []
        for task in due_tasks:
            assert task.deadline is not None and task.assignee_id is not None
            deadline = _as_utc(task.deadline)
            task.deadline_reminded_for = task.deadline  # đánh dấu đã nhắc cho đúng deadline này
            events.append(
                DeadlineApproaching(
                    project_id=task.project_id,
                    actor_id=None,  # hệ thống
                    task_id=task.id,
                    title=task.title,
                    assignee_id=task.assignee_id,
                    deadline=deadline,
                    hours_left=max(1, math.ceil((deadline - now).total_seconds() / 3600)),
                )
            )
        if not events:
            return 0
        await self.uow.commit()
        await self.events.publish_all(events)
        return len(events)


class DeadlineReminderScheduler:
    """Tác vụ nền: chạy một lượt ngay khi khởi động, sau đó lặp lại mỗi `interval_seconds`.

    interval_seconds <= 0 -> tắt (test dùng cách này để không có tác vụ nền chạy ngầm).
    Mỗi lượt dùng session riêng; lỗi một lượt chỉ ghi log, vòng lặp vẫn tiếp tục.
    """

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        event_bus: EventBus,
        interval_seconds: float,
        window_hours: float,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self._session_factory = session_factory
        self._event_bus = event_bus
        self.interval_seconds = interval_seconds
        self.window = timedelta(hours=window_hours)
        self._clock = clock
        self._task: asyncio.Task[None] | None = None

    @property
    def running(self) -> bool:
        return self._task is not None and not self._task.done()

    async def run_once(self) -> int:
        async with self._session_factory() as session:
            service = DeadlineReminderService(
                TaskRepository(session), UnitOfWork(session), self._event_bus, self._clock, self.window
            )
            return await service.run_once()

    async def _loop(self) -> None:
        while True:
            try:
                reminded = await self.run_once()
                if reminded:
                    logger.info("Đã nhắc hạn %d task", reminded)
            except Exception:
                logger.exception("Lượt nhắc hạn thất bại")
            await asyncio.sleep(self.interval_seconds)

    def start(self) -> None:
        if self.interval_seconds <= 0 or self.running:
            return
        self._task = asyncio.create_task(self._loop(), name="deadline-reminder")

    async def stop(self) -> None:
        if self._task is None:
            return
        self._task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await self._task
        self._task = None
