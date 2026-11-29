"""
Pattern: Factory
- Factory: TaskFactory — điểm duy nhất tạo Task; chọn "creator" theo `task_type` qua bảng đăng ký.
- Creator trừu tượng: TaskCreator — khung tạo task chung (kiểm tra task cha, giá trị mặc định...).
- Concrete Creator: FeatureTaskCreator, BugTaskCreator, StoryTaskCreator — quy tắc riêng từng loại.
Lý do dùng: mỗi loại task có quy tắc khởi tạo khác nhau; Service chỉ gọi `factory.create(...)`
mà không cần if/elif theo loại. Thêm loại mới (vd: Epic) = viết thêm một Creator rồi `register()`,
không sửa Service (nguyên tắc Open/Closed).

Quy tắc theo loại:
| Loại    | Ưu tiên mặc định | Được làm con của | Ràng buộc khác                                |
|---------|------------------|------------------|-----------------------------------------------|
| Story   | MEDIUM           | (không — luôn là gốc) | Không có mô tả -> tự điền mẫu user story |
| Feature | MEDIUM           | Story, Feature   |                                               |
| Bug     | HIGH             | Story, Feature   | Bắt buộc có mô tả (các bước tái hiện lỗi)     |
"""

from abc import ABC
from collections.abc import Iterable
from typing import ClassVar

from app.core.exceptions import BusinessRuleError
from app.model.entities import Task, TaskPriority, TaskStatus, TaskType
from app.views.task import TaskCreate


class TaskCreator(ABC):
    """Creator trừu tượng: các bước tạo task chung; lớp con chỉ khai báo/override phần khác biệt."""

    task_type: ClassVar[TaskType]
    default_priority: ClassVar[TaskPriority] = TaskPriority.MEDIUM
    allowed_parent_types: ClassVar[frozenset[TaskType]] = frozenset()

    def create(
        self,
        data: TaskCreate,
        *,
        project_id: int,
        column_id: int,
        creator_id: int | None,
        position: int,
        parent: Task | None = None,
    ) -> Task:
        self._check_parent(parent)
        self.validate(data)
        return Task(
            project_id=project_id,
            column_id=column_id,
            parent_id=parent.id if parent else None,
            creator_id=creator_id,
            assignee_id=data.assignee_id,
            title=data.title,
            description=self.prepare_description(data.description),
            task_type=self.task_type,
            priority=data.priority or self.default_priority,
            status=TaskStatus.TODO,  # task mới luôn bắt đầu ở To Do
            deadline=data.deadline,
            position=position,
        )

    def _check_parent(self, parent: Task | None) -> None:
        if parent is None:
            return
        if parent.task_type not in self.allowed_parent_types:
            allowed = ", ".join(t.value for t in sorted(self.allowed_parent_types)) or "không có"
            raise BusinessRuleError(
                f"Task loại '{self.task_type.value}' không thể là con của '{parent.task_type.value}'"
                f" (cho phép: {allowed})"
            )

    def validate(self, data: TaskCreate) -> None:
        """Ràng buộc riêng của từng loại; mặc định không có."""

    def prepare_description(self, description: str | None) -> str | None:
        return description


class FeatureTaskCreator(TaskCreator):
    """Tính năng: có thể là con của Story hoặc chia nhỏ thành Feature con."""

    task_type = TaskType.FEATURE
    allowed_parent_types = frozenset({TaskType.STORY, TaskType.FEATURE})


class BugTaskCreator(TaskCreator):
    """Lỗi: ưu tiên cao mặc định, bắt buộc mô tả cách tái hiện."""

    task_type = TaskType.BUG
    default_priority = TaskPriority.HIGH
    allowed_parent_types = frozenset({TaskType.STORY, TaskType.FEATURE})

    def validate(self, data: TaskCreate) -> None:
        if not data.description or not data.description.strip():
            raise BusinessRuleError("Bug phải có mô tả (các bước tái hiện lỗi)")


class StoryTaskCreator(TaskCreator):
    """User story: luôn là task gốc, gom các Feature/Bug bên dưới."""

    task_type = TaskType.STORY
    allowed_parent_types = frozenset()
    STORY_TEMPLATE: ClassVar[str] = "Là <vai trò>, tôi muốn <mục tiêu> để <lợi ích>."

    def prepare_description(self, description: str | None) -> str | None:
        if description and description.strip():
            return description
        return self.STORY_TEMPLATE


class TaskFactory:
    """Factory: tra bảng đăng ký theo task_type rồi ủy quyền cho Creator tương ứng."""

    def __init__(self, creators: Iterable[TaskCreator] | None = None) -> None:
        self._creators: dict[TaskType, TaskCreator] = {}
        for creator in creators or (FeatureTaskCreator(), BugTaskCreator(), StoryTaskCreator()):
            self.register(creator)

    def register(self, creator: TaskCreator) -> None:
        self._creators[creator.task_type] = creator

    def supported_types(self) -> list[TaskType]:
        return list(self._creators)

    def create(
        self,
        data: TaskCreate,
        *,
        project_id: int,
        column_id: int,
        creator_id: int | None,
        position: int,
        parent: Task | None = None,
    ) -> Task:
        creator = self._creators.get(data.task_type)
        if creator is None:
            raise BusinessRuleError(f"Chưa hỗ trợ loại task '{data.task_type.value}'")
        return creator.create(
            data,
            project_id=project_id,
            column_id=column_id,
            creator_id=creator_id,
            position=position,
            parent=parent,
        )


default_task_factory = TaskFactory()
