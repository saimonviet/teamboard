"""Domain Event: "điều đã xảy ra" trong nghiệp vụ. Service phát event qua EventBus sau khi commit;
các handler (thông báo, nhật ký) tự lắng nghe — Service không gọi trực tiếp các module đó.

Mỗi event tự mô tả cách ghi nhật ký: `action`, `entity_type`, `entity_field` (trường chứa id đối tượng).
Event mang sẵn dữ liệu cần thiết (assignee_id, creator_id, title...) để handler không phải truy vấn lại.
"""

from dataclasses import dataclass, field, fields
from datetime import datetime
from enum import Enum
from typing import Any, ClassVar

from app.model.entities import ProjectRole, TaskStatus, TaskType
from app.model.entities.base import utc_now

_BASE_FIELDS = frozenset({"project_id", "actor_id", "occurred_at"})


@dataclass(frozen=True, kw_only=True)
class DomainEvent:
    """Lớp gốc. Handler đăng ký với DomainEvent sẽ nhận MỌI event (dùng cho ActivityLogHandler)."""

    action: ClassVar[str] = "event"
    entity_type: ClassVar[str] = "unknown"
    entity_field: ClassVar[str | None] = None

    project_id: int
    actor_id: int | None
    occurred_at: datetime = field(default_factory=utc_now)

    @property
    def entity_id(self) -> int | None:
        return getattr(self, self.entity_field) if self.entity_field else None

    def details(self) -> dict[str, Any]:
        """Các trường riêng của event, đã chuyển về kiểu JSON được (lưu vào ActivityLog.details)."""
        result: dict[str, Any] = {}
        for item in fields(self):
            if item.name in _BASE_FIELDS:
                continue
            value = getattr(self, item.name)
            if isinstance(value, Enum):
                value = value.value
            elif isinstance(value, datetime):
                value = value.isoformat()
            result[item.name] = value
        return result


# ---------- Dự án ----------
@dataclass(frozen=True, kw_only=True)
class ProjectCreated(DomainEvent):
    action = "project.created"
    entity_type = "project"
    entity_field = "project_id"

    project_name: str


@dataclass(frozen=True, kw_only=True)
class MemberAdded(DomainEvent):
    action = "member.added"
    entity_type = "member"
    entity_field = "user_id"

    user_id: int
    role: ProjectRole
    project_name: str


# ---------- Task ----------
@dataclass(frozen=True, kw_only=True)
class TaskCreated(DomainEvent):
    action = "task.created"
    entity_type = "task"
    entity_field = "task_id"

    task_id: int
    title: str
    task_type: TaskType
    parent_id: int | None = None


@dataclass(frozen=True, kw_only=True)
class TaskAssigned(DomainEvent):
    action = "task.assigned"
    entity_type = "task"
    entity_field = "task_id"

    task_id: int
    title: str
    assignee_id: int
    previous_assignee_id: int | None = None


@dataclass(frozen=True, kw_only=True)
class TaskStatusChanged(DomainEvent):
    action = "task.status_changed"
    entity_type = "task"
    entity_field = "task_id"

    task_id: int
    title: str
    from_status: TaskStatus
    to_status: TaskStatus
    assignee_id: int | None = None
    creator_id: int | None = None


@dataclass(frozen=True, kw_only=True)
class DeadlineApproaching(DomainEvent):
    """Task sắp đến hạn — do DeadlineReminderScheduler phát (actor_id = None: hệ thống)."""

    action = "task.deadline_soon"
    entity_type = "task"
    entity_field = "task_id"

    task_id: int
    title: str
    assignee_id: int
    deadline: datetime
    hours_left: int


@dataclass(frozen=True, kw_only=True)
class TaskDeleted(DomainEvent):
    action = "task.deleted"
    entity_type = "task"
    entity_field = "task_id"

    task_id: int
    title: str


# ---------- Bình luận ----------
@dataclass(frozen=True, kw_only=True)
class CommentAdded(DomainEvent):
    action = "comment.added"
    entity_type = "comment"
    entity_field = "comment_id"

    comment_id: int
    task_id: int
    task_title: str
    preview: str
    assignee_id: int | None = None
    creator_id: int | None = None
