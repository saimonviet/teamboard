"""Khởi tạo async engine, session factory và dependency `get_db` cho FastAPI."""

from collections.abc import AsyncIterator
from typing import Any

from sqlalchemy import event
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import get_settings


def build_engine(database_url: str, echo: bool = False) -> AsyncEngine:
    """Tạo AsyncEngine; với SQLite thì bật ràng buộc khóa ngoại (mặc định SQLite tắt)."""
    engine = create_async_engine(database_url, echo=echo, future=True)

    if database_url.startswith("sqlite"):

        @event.listens_for(engine.sync_engine, "connect")
        def _enable_sqlite_fk(dbapi_connection: Any, _record: Any) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return engine


def build_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    """expire_on_commit=False để đối tượng vẫn đọc được sau commit (quan trọng với async)."""
    return async_sessionmaker(engine, expire_on_commit=False, autoflush=False)


_settings = get_settings()
engine: AsyncEngine = build_engine(_settings.database_url, echo=_settings.db_echo)
SessionLocal: async_sessionmaker[AsyncSession] = build_session_factory(engine)


async def get_db() -> AsyncIterator[AsyncSession]:
    """FastAPI dependency: mỗi request một AsyncSession, rollback nếu có lỗi."""
    async with SessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
