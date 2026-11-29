from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict

from app.model.entities import NotificationType
from app.views.user import UserPublic


class NotificationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    type: NotificationType
    title: str
    message: str
    project_id: int | None
    task_id: int | None
    is_read: bool
    created_at: datetime


class NotificationList(BaseModel):
    items: list[NotificationRead]
    unread_count: int


class MarkAllReadResult(BaseModel):
    updated: int


class ActivityRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    actor: UserPublic | None
    action: str
    entity_type: str
    entity_id: int | None
    details: dict[str, Any] | None
    created_at: datetime
