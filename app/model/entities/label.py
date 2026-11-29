from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.model.entities.base import Base
from app.model.entities.task import task_labels

if TYPE_CHECKING:
    from app.model.entities.project import Project
    from app.model.entities.task import Task


class Label(Base):
    """Nhãn thuộc phạm vi một dự án (tên nhãn không trùng trong cùng dự án)."""

    __tablename__ = "labels"
    __table_args__ = (UniqueConstraint("project_id", "name", name="uq_labels_project_id_name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(50))
    color: Mapped[str] = mapped_column(String(7), default="#64748b")  # mã màu hex

    project: Mapped[Project] = relationship(back_populates="labels")
    tasks: Mapped[list[Task]] = relationship(
        secondary=task_labels, back_populates="labels", passive_deletes=True
    )
