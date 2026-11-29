from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Table, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.model.entities.base import Base, TimestampMixin
from app.model.entities.enums import TaskPriority, TaskStatus, TaskType, str_enum

if TYPE_CHECKING:
    from app.model.entities.board import BoardColumn
    from app.model.entities.comment import Comment
    from app.model.entities.label import Label
    from app.model.entities.project import Project
    from app.model.entities.user import User


# Bảng trung gian nhiều-nhiều Task <-> Label
task_labels = Table(
    "task_labels",
    Base.metadata,
    Column("task_id", ForeignKey("tasks.id", ondelete="CASCADE"), primary_key=True),
    Column("label_id", ForeignKey("labels.id", ondelete="CASCADE"), primary_key=True),
)


class Task(TimestampMixin, Base):
    """Công việc. `parent_id` tự tham chiếu tạo cây task cha/con (nền tảng cho Composite pattern)."""

    __tablename__ = "tasks"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    column_id: Mapped[int | None] = mapped_column(
        ForeignKey("board_columns.id", ondelete="SET NULL"), index=True
    )
    parent_id: Mapped[int | None] = mapped_column(
        ForeignKey("tasks.id", ondelete="CASCADE"), index=True
    )
    assignee_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    creator_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))

    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    task_type: Mapped[TaskType] = mapped_column(
        str_enum(TaskType, "task_type"), default=TaskType.FEATURE
    )
    priority: Mapped[TaskPriority] = mapped_column(
        str_enum(TaskPriority, "task_priority"), default=TaskPriority.MEDIUM
    )
    status: Mapped[TaskStatus] = mapped_column(
        str_enum(TaskStatus, "task_status"), default=TaskStatus.TODO, index=True
    )
    deadline: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    # Thứ tự trong cột (0, 1, 2, ...); Command di chuyển/sắp xếp sẽ cập nhật trường này
    position: Mapped[int] = mapped_column(Integer, default=0)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Deadline đã được nhắc "sắp đến hạn" (khác deadline hiện tại -> deadline đã đổi -> nhắc lại)
    deadline_reminded_for: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    project: Mapped[Project] = relationship(back_populates="tasks")
    column: Mapped[BoardColumn | None] = relationship(back_populates="tasks")
    assignee: Mapped[User | None] = relationship(foreign_keys=[assignee_id])
    creator: Mapped[User | None] = relationship(foreign_keys=[creator_id])

    parent: Mapped[Task | None] = relationship(back_populates="subtasks", remote_side=[id])
    subtasks: Mapped[list[Task]] = relationship(
        back_populates="parent", cascade="all, delete-orphan", passive_deletes=True
    )

    # passive_deletes: để DB tự xóa dòng task_labels (ON DELETE CASCADE), tránh lazy-load trong async
    labels: Mapped[list[Label]] = relationship(
        secondary=task_labels, back_populates="tasks", passive_deletes=True
    )
    comments: Mapped[list[Comment]] = relationship(
        back_populates="task",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="Comment.created_at",
    )

    def __repr__(self) -> str:
        return f"<Task id={self.id} title={self.title!r} status={self.status}>"
