from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.model.entities.base import Base, TimestampMixin
from app.model.entities.enums import TaskStatus, str_enum

if TYPE_CHECKING:
    from app.model.entities.project import Project
    from app.model.entities.task import Task


class Board(TimestampMixin, Base):
    """Bảng Kanban của dự án (1 dự án - 1 board, ràng buộc unique project_id)."""

    __tablename__ = "boards"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), unique=True
    )
    name: Mapped[str] = mapped_column(String(150))

    project: Mapped[Project] = relationship(back_populates="board")
    columns: Mapped[list[BoardColumn]] = relationship(
        back_populates="board",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="BoardColumn.position",
    )


class BoardColumn(TimestampMixin, Base):
    """Cột trên board (thực thể "Column").

    Đặt tên lớp BoardColumn / bảng board_columns để tránh trùng với `sqlalchemy.Column`
    và từ khóa SQL COLUMN. Trường `status` ánh xạ cột sang trạng thái task, để khi kéo
    task sang cột khác, State pattern biết trạng thái đích cần kiểm tra.
    """

    __tablename__ = "board_columns"

    id: Mapped[int] = mapped_column(primary_key=True)
    board_id: Mapped[int] = mapped_column(ForeignKey("boards.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    position: Mapped[int] = mapped_column(Integer)
    status: Mapped[TaskStatus] = mapped_column(str_enum(TaskStatus, "column_status"))

    board: Mapped[Board] = relationship(back_populates="columns")
    tasks: Mapped[list[Task]] = relationship(back_populates="column", order_by="Task.position")

    def __repr__(self) -> str:
        return f"<BoardColumn id={self.id} name={self.name!r} status={self.status}>"
