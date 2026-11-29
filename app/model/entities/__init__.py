"""Entity SQLAlchemy (một phần của MODEL trong MVC) ánh xạ các bảng dữ liệu.

File này import tất cả entity để Base.metadata biết đủ bảng (Alembic autogenerate & tạo bảng khi test).
"""

from app.model.entities.activity_log import ActivityLog
from app.model.entities.base import Base
from app.model.entities.board import Board, BoardColumn
from app.model.entities.comment import Comment
from app.model.entities.enums import (
    NotificationType,
    ProjectRole,
    TaskPriority,
    TaskStatus,
    TaskType,
)
from app.model.entities.label import Label
from app.model.entities.notification import Notification
from app.model.entities.project import Project, ProjectMember
from app.model.entities.task import Task, task_labels
from app.model.entities.user import User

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
