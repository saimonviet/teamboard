"""WebSocket realtime: dùng TestClient đồng bộ của Starlette (httpx AsyncClient không hỗ trợ WebSocket).

App, engine và mọi kết nối DB đều được tạo bên trong event loop của TestClient.
"""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from starlette.websockets import WebSocketDisconnect

from app.core.database import build_engine, build_session_factory
from app.model.entities import Base
from tests.conftest import make_test_app


@pytest.fixture
def tc(tmp_path: Path) -> Iterator[TestClient]:
    db_file = (tmp_path / "ws.db").as_posix()
    sync_engine = create_engine(f"sqlite:///{db_file}")
    Base.metadata.create_all(sync_engine)
    sync_engine.dispose()

    engine = build_engine(f"sqlite+aiosqlite:///{db_file}")
    app = make_test_app(build_session_factory(engine))
    with TestClient(app) as client:
        yield client
        client.portal.call(engine.dispose)


def _register(tc: TestClient, email: str, name: str) -> tuple[int, str]:
    r = tc.post("/api/auth/register", json={"email": email, "password": "secret123", "full_name": name})
    user_id: int = r.json()["id"]
    token: str = tc.post("/api/auth/login", json={"email": email, "password": "secret123"}).json()["access_token"]
    return user_id, token


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_websocket_receives_realtime_notification(tc: TestClient) -> None:
    _, owner_token = _register(tc, "owner@example.com", "Chủ")
    member_id, member_token = _register(tc, "member@example.com", "Mem")
    project: dict[str, Any] = tc.post("/api/projects", json={"name": "P"}, headers=_auth(owner_token)).json()
    tc.post(f"/api/projects/{project['id']}/members", json={"email": "member@example.com"}, headers=_auth(owner_token))

    with tc.websocket_connect(f"/api/ws?token={member_token}") as ws:
        ws.send_text("ping")
        assert ws.receive_text() == "pong"

        r = tc.post(
            f"/api/projects/{project['id']}/tasks",
            json={"title": "Realtime", "assignee_id": member_id},
            headers=_auth(owner_token),
        )
        assert r.status_code == 201
        message = ws.receive_json()

    assert message["type"] == "notification"
    assert message["data"]["type"] == "task_assigned"
    assert message["data"]["message"] == 'Chủ đã giao cho bạn task "Realtime"'
    assert message["data"]["is_read"] is False

    # Thông báo đẩy qua WebSocket cũng chính là bản ghi lưu trong DB
    stored = tc.get("/api/notifications", headers=_auth(member_token)).json()["items"][0]
    assert stored["id"] == message["data"]["id"]


def test_websocket_rejects_invalid_token(tc: TestClient) -> None:
    with pytest.raises(WebSocketDisconnect) as exc_info:
        with tc.websocket_connect("/api/ws?token=not-a-jwt"):
            pass
    assert exc_info.value.code == 1008
