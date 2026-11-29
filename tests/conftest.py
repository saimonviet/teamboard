"""Fixture dùng chung cho test. Mỗi test có một DB SQLite riêng (file tạm) để cô lập dữ liệu."""

import os
import tempfile
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path

# Đặt biến môi trường TRƯỚC khi import app (Settings đọc env lúc import).
_TMP_DIR = Path(tempfile.mkdtemp(prefix="kanban-test-"))
os.environ["JWT_SECRET_KEY"] = "test-secret-key-not-for-production"
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{(_TMP_DIR / 'default.db').as_posix()}"
os.environ["APP_ENV"] = "test"
os.environ["BCRYPT_ROUNDS"] = "4"  # băm nhanh cho test
os.environ["DEADLINE_REMINDER_INTERVAL_SECONDS"] = "0"  # tắt tác vụ nền; test gọi run_once() trực tiếp

import pytest  # noqa: E402
from fastapi import FastAPI  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker  # noqa: E402

from app.core.database import build_engine, build_session_factory, get_db  # noqa: E402
from app.main import create_app  # noqa: E402
from app.model.entities import Base  # noqa: E402


@pytest.fixture
async def engine(tmp_path: Path) -> AsyncIterator[AsyncEngine]:
    """Engine trỏ tới file SQLite tạm, tạo sẵn toàn bộ bảng từ metadata."""
    test_engine = build_engine(f"sqlite+aiosqlite:///{(tmp_path / 'test.db').as_posix()}")
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield test_engine
    await test_engine.dispose()


@pytest.fixture
async def session(engine: AsyncEngine) -> AsyncIterator[AsyncSession]:
    async with build_session_factory(engine)() as db_session:
        yield db_session


@pytest.fixture
def session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return build_session_factory(engine)


def make_test_app(factory: async_sessionmaker[AsyncSession]) -> FastAPI:
    """App dùng DB test cho cả request (get_db) lẫn event handler (session_factory)."""
    app = create_app(session_factory=factory)

    async def _override_get_db() -> AsyncIterator[AsyncSession]:
        async with factory() as db_session:
            yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    return app


@pytest.fixture
def app(session_factory: async_sessionmaker[AsyncSession]) -> FastAPI:
    return make_test_app(session_factory)


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[AsyncClient]:
    """HTTP client gọi thẳng ASGI app, dependency get_db được thay bằng DB test."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as http_client:
        yield http_client


@dataclass(frozen=True)
class AuthUser:
    """Người dùng đã đăng ký + header Bearer để gọi API."""

    id: int
    email: str
    headers: dict[str, str]


RegisterUser = Callable[..., Awaitable[AuthUser]]


@pytest.fixture
def register_user(client: AsyncClient) -> RegisterUser:
    """Factory: đăng ký + đăng nhập qua API, trả AuthUser."""

    async def _register(email: str, password: str = "secret123", full_name: str = "Test User") -> AuthUser:
        response = await client.post(
            "/api/auth/register",
            json={"email": email, "password": password, "full_name": full_name},
        )
        assert response.status_code == 201, response.text
        user_id = response.json()["id"]
        response = await client.post("/api/auth/login", json={"email": email, "password": password})
        assert response.status_code == 200, response.text
        token = response.json()["access_token"]
        return AuthUser(id=user_id, email=email, headers={"Authorization": f"Bearer {token}"})

    return _register
