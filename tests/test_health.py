from collections.abc import AsyncIterator
from pathlib import Path

from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import build_engine, build_session_factory, get_db
from app.main import create_app


async def test_health_ok(client: AsyncClient) -> None:
    response = await client.get("/api/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"] == "ok"
    assert body["environment"] == "test"


async def test_health_returns_503_when_database_unreachable(tmp_path: Path) -> None:
    # Trỏ tới thư mục không tồn tại -> SQLite không mở được file -> lỗi kết nối
    broken_url = f"sqlite+aiosqlite:///{(tmp_path / 'missing' / 'x.db').as_posix()}"
    broken_engine = build_engine(broken_url)
    factory = build_session_factory(broken_engine)

    async def _broken_db() -> AsyncIterator[AsyncSession]:
        async with factory() as db_session:
            yield db_session

    app = create_app()
    app.dependency_overrides[get_db] = _broken_db
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as http_client:
        response = await http_client.get("/api/health")

    await broken_engine.dispose()
    assert response.status_code == 503
    assert response.json()["database"] == "unavailable"
    assert response.json()["status"] == "degraded"
