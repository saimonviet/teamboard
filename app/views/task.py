from datetime import datetime, timezone
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.model.entities import TaskPriority, TaskStatus, TaskType
from app.views.user import UserPublic


def _as_utc(value: datetime | None) -> datetime | None:
    """Deadline không có múi giờ được hiểu là UTC."""
    if value is None or value.tzinfo is not None:
        return value
    return value.replace(tzinfo=timezone.utc)


# ---------- Input ----------
class TaskCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=10_000)
    task_type: TaskType = TaskType.FEATURE
    priority: TaskPriority | None = None  # None -> TaskFactory chọn mặc định theo loại
    deadline: datetime | None = None
    assignee_id: int | None = None
    parent_id: int | None = None

    _utc_deadline = field_validator("deadline")(_as_utc)

    @field_validator("title")
    @classmethod
    def _strip_title(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Tiêu đề không được để trống")
        return value


class TaskUpdate(BaseModel):
    """PATCH: không có `status` (chỉ đổi qua move/status để State kiểm soát) và không đổi `task_type`."""

    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=10_000)
    priority: TaskPriority | None = None
    deadline: datetime | None = None
    assignee_id: int | None = None

    _utc_deadline = field_validator("deadline")(_as_utc)

    @model_validator(mode="after")
    def _required_not_null(self) -> Self:
        for field in ("title", "priority"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"Trường '{field}' không được để trống")
        return self


class TaskMove(BaseModel):
    """Kéo thả: đưa task tới `column_id` tại vị trí `position` (0 = đầu cột; lớn hơn số task = cuối cột)."""

    column_id: int
    position: int = Field(ge=0)


class TaskStatusChange(BaseModel):
    status: TaskStatus


# ---------- Output ----------
class TaskNode(BaseModel):
    """Một nút trong cây task (Composite) — đệ quy."""

    id: int
    title: str
    task_type: TaskType
    status: TaskStatus
    progress: float
    subtasks: list["TaskNode"] = []


class TaskCard(BaseModel):
    """Thẻ task trên board."""

    id: int
    title: str
    task_type: TaskType
    priority: TaskPriority
    status: TaskStatus
    position: int
    parent_id: int | None
    deadline: datetime | None
    assignee: UserPublic | None
    subtask_count: int
    completed_subtask_count: int
    progress: float
    allowed_statuses: list[TaskStatus]  # để frontend biết cột nào được thả vào


class TaskDetail(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    column_id: int | None
    parent_id: int | None
    title: str
    description: str | None
    task_type: TaskType
    priority: TaskPriority
    status: TaskStatus
    position: int
    deadline: datetime | None
    completed_at: datetime | None
    creator_id: int | None
    assignee: UserPublic | None
    created_at: datetime
    updated_at: datetime
    progress: float
    allowed_statuses: list[TaskStatus]
    subtasks: list[TaskNode]


class BoardColumnView(BaseModel):
    id: int
    name: str
    position: int
    status: TaskStatus
    tasks: list[TaskCard]


class BoardView(BaseModel):
    id: int
    project_id: int
    name: str
    columns: list[BoardColumnView]


class TaskMoveResult(BaseModel):
    """Kết quả di chuyển — giữ cả vị trí CŨ để giai đoạn Command dùng cho undo()."""

    task_id: int
    from_column_id: int | None
    from_position: int
    from_status: TaskStatus
    to_column_id: int
    to_position: int
    to_status: TaskStatus

    @property
    def status_changed(self) -> bool:
        return self.from_status != self.to_status
