"""Import tất cả entity để Base.metadata biết đủ bảng (Alembic autogenerate & tạo bảng khi test)."""

from app.models.activity_log import ActivityLog
from app.models.base import Base
from app.models.board import Board, BoardColumn
from app.models.comment import Comment
from app.models.enums import (
    NotificationType,
    ProjectRole,
    TaskPriority,
    TaskStatus,
    TaskType,
)
from app.models.label import Label
from app.models.notification import Notification
from app.models.project import Project, ProjectMember
from app.models.task import Task, task_labels
from app.models.user import User

__all__ = [
    "ActivityLog",
    "Base",
    "Board",
    "BoardColumn",
    "Comment",
    "Label",
    "Notification",
    "NotificationType",
    "Project",
    "ProjectMember",
    "ProjectRole",
    "Task",
    "TaskPriority",
    "TaskStatus",
    "TaskType",
    "User",
    "task_labels",
]
