"""WebSocket nhận thông báo realtime: ws://host/api/ws?token=<JWT>.

Server đẩy: {"type": "notification", "data": {...NotificationRead}}.
Client có thể gửi "ping" để giữ kết nối, server trả "pong".
"""

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect, status

from app.controllers.dependencies import authenticate_websocket, get_connection_manager
from app.core.exceptions import AuthenticationError

router = APIRouter(tags=["realtime"])


@router.websocket("/ws")
async def notifications_socket(websocket: WebSocket, token: str = Query(...)) -> None:
    try:
        user = await authenticate_websocket(websocket, token)
    except AuthenticationError:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    manager = get_connection_manager(websocket)
    await manager.connect(user.id, websocket)
    try:
        while True:
            text = await websocket.receive_text()
            if text == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        pass
    finally:
        manager.disconnect(user.id, websocket)
