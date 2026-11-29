"""Điểm khởi chạy ứng dụng FastAPI."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.controllers.error_handlers import register_exception_handlers
from app.controllers.router import api_router
from app.core.config import get_settings
from app.core.connection_manager import ConnectionManager
from app.core.database import SessionLocal, engine
from app.model.events.setup import build_event_bus
from app.model.patterns.command import CommandHistoryRegistry
from app.model.services.deadline_reminder import DeadlineReminderScheduler


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Khởi động/tắt ứng dụng. Schema DB do Alembic quản lý, KHÔNG gọi create_all ở đây."""
    scheduler: DeadlineReminderScheduler = app.state.deadline_scheduler
    scheduler.start()  # tác vụ nền nhắc việc sắp đến hạn
    try:
        yield
    finally:
        await scheduler.stop()
        await engine.dispose()


def create_app(session_factory: async_sessionmaker[AsyncSession] | None = None) -> FastAPI:
    """Application factory: dựng FastAPI app, middleware, router và các đối tượng dùng chung.

    `session_factory` cho phép test trỏ các event handler vào DB test.
    """
    settings = get_settings()
    factory = session_factory or SessionLocal

    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        debug=settings.debug,
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Đối tượng sống suốt vòng đời app
    connections = ConnectionManager()
    app.state.session_factory = factory
    app.state.connection_manager = connections
    app.state.event_bus = build_event_bus(factory, connections, settings)
    app.state.command_histories = CommandHistoryRegistry(limit=settings.undo_history_limit)
    app.state.deadline_scheduler = DeadlineReminderScheduler(
        factory,
        app.state.event_bus,
        interval_seconds=settings.deadline_reminder_interval_seconds,
        window_hours=settings.deadline_reminder_window_hours,
    )

    register_exception_handlers(app)
    app.include_router(api_router, prefix=settings.api_prefix)
    return app


app = create_app()
