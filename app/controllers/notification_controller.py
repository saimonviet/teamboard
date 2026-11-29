from fastapi import APIRouter, Query

from app.controllers.dependencies import NotificationServiceDep
from app.model.entities import Notification
from app.views.notification import MarkAllReadResult, NotificationList, NotificationRead

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("", response_model=NotificationList)
async def list_notifications(
    service: NotificationServiceDep,
    unread_only: bool = False,
    limit: int = Query(default=50, ge=1, le=200),
) -> NotificationList:
    return await service.list(unread_only=unread_only, limit=limit)


@router.post("/read-all", response_model=MarkAllReadResult)
async def mark_all_read(service: NotificationServiceDep) -> MarkAllReadResult:
    return MarkAllReadResult(updated=await service.mark_all_read())


@router.post("/{notification_id}/read", response_model=NotificationRead)
async def mark_read(notification_id: int, service: NotificationServiceDep) -> Notification:
    return await service.mark_read(notification_id)
