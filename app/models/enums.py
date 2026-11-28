"""Các Enum nghiệp vụ dùng chung cho models, schemas và patterns."""

from enum import StrEnum

from sqlalchemy import Enum as SAEnum


class ProjectRole(StrEnum):
    """Vai trò của thành viên trong một dự án."""

    OWNER = "owner"
    MANAGER = "manager"
    MEMBER = "member"


class TaskType(StrEnum):
    """Loại task — TaskFactory (giai đoạn sau) tạo task theo loại này."""

    FEATURE = "feature"
    BUG = "bug"
    STORY = "story"


class TaskPriority(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"


class TaskStatus(StrEnum):
    """Trạng thái vòng đời task — mỗi giá trị ứng với một lớp State (TodoState, InProgressState, ...)."""

    TODO = "todo"
    IN_PROGRESS = "in_progress"
    REVIEW = "review"
    DONE = "done"


PROJECT_ROLE_LABELS: dict[ProjectRole, str] = {
    ProjectRole.OWNER: "Chủ dự án",
    ProjectRole.MANAGER: "Quản lý",
    ProjectRole.MEMBER: "Thành viên",
}

TASK_STATUS_LABELS: dict[TaskStatus, str] = {
    TaskStatus.TODO: "To Do",
    TaskStatus.IN_PROGRESS: "In Progress",
    TaskStatus.REVIEW: "Review",
    TaskStatus.DONE: "Done",
}

TASK_TYPE_LABELS: dict[TaskType, str] = {
    TaskType.FEATURE: "Feature",
    TaskType.BUG: "Bug",
    TaskType.STORY: "Story",
}


class NotificationType(StrEnum):
    TASK_ASSIGNED = "task_assigned"
    STATUS_CHANGED = "status_changed"
    COMMENT_ADDED = "comment_added"
    DEADLINE_SOON = "deadline_soon"
    MEMBER_ADDED = "member_added"


def str_enum(enum_cls: type[StrEnum], name: str) -> SAEnum:
    """Lưu Enum dưới dạng VARCHAR (native_enum=False) theo *value*, chạy giống nhau trên SQLite và PostgreSQL."""
    return SAEnum(
        enum_cls,
        name=name,
        native_enum=False,
        length=32,
        values_callable=lambda cls: [member.value for member in cls],
        validate_strings=True,
    )
