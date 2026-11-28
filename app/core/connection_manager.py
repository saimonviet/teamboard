"""Quản lý kết nối WebSocket theo user (một user có thể mở nhiều tab/thiết bị).

Lưu trong bộ nhớ tiến trình: đủ cho 1 instance. Chạy nhiều instance thì cần thay bằng
Redis Pub/Sub — chỉ phải sửa lớp này, InAppChannel không đổi.
"""

import logging
from collections import defaultdict
from typing import Any, Protocol

logger = logging.getLogger(__name__)


class JsonWebSocket(Protocol):
    """Phần interface của WebSocket mà manager cần (giúp test bằng đối tượng giả)."""

    async def accept(self) -> None: ...

    async def send_json(self, data: Any) -> None: ...


class ConnectionManager:
    def __init__(self) -> None:
        self._connections: dict[int, set[JsonWebSocket]] = defaultdict(set)

    async def connect(self, user_id: int, websocket: JsonWebSocket) -> None:
        await websocket.accept()
        self._connections[user_id].add(websocket)

    def disconnect(self, user_id: int, websocket: JsonWebSocket) -> None:
        sockets = self._connections.get(user_id)
        if sockets is None:
            return
        sockets.discard(websocket)
        if not sockets:
            del self._connections[user_id]

    def is_online(self, user_id: int) -> bool:
        return bool(self._connections.get(user_id))

    def connection_count(self, user_id: int) -> int:
        return len(self._connections.get(user_id, ()))

    async def send_to_user(self, user_id: int, message: dict[str, Any]) -> int:
        """Gửi tới mọi kết nối của user; kết nối hỏng bị gỡ. Trả về số kết nối gửi thành công."""
        sent = 0
        for websocket in list(self._connections.get(user_id, ())):
            try:
                await websocket.send_json(message)
                sent += 1
            except Exception:
                logger.warning("Gửi WebSocket tới user %s thất bại, gỡ kết nối", user_id)
                self.disconnect(user_id, websocket)
        return sent
