from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import JSON, DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.model.entities.base import Base, utc_now

if TYPE_CHECKING:
    from app.model.entities.project import Project
    from app.model.entities.user import User


class ActivityLog(Base):
    """Nhật ký hoạt động: ai (actor) làm gì (action) với đối tượng nào (entity), lúc nào.

    Chỉ được ghi thêm (append-only) bởi ActivityLogHandler.
    """

    __tablename__ = "activity_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    action: Mapped[str] = mapped_column(String(50))  # vd: task.created, task.moved
    entity_type: Mapped[str] = mapped_column(String(30))  # vd: task, comment, member
    entity_id: Mapped[int | None]
    details: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, server_default=func.now(), index=True
    )

    project: Mapped[Project] = relationship(back_populates="activity_logs")
    actor: Mapped[User | None] = relationship()
