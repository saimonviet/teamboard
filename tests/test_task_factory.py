"""Unit test Factory pattern — tạo task theo loại (không cần DB)."""

from typing import Any, ClassVar

import pytest

from app.core.exceptions import BusinessRuleError
from app.model.entities import Task, TaskPriority, TaskStatus, TaskType
from app.model.patterns.factory import StoryTaskCreator, TaskCreator, TaskFactory
from app.views.task import TaskCreate

CTX: dict[str, Any] = {"project_id": 1, "column_id": 10, "creator_id": 7, "position": 3}


def _parent(task_type: TaskType) -> Task:
    return Task(id=99, title="parent", task_type=task_type, status=TaskStatus.TODO)


@pytest.fixture
def factory() -> TaskFactory:
    return TaskFactory()


@pytest.mark.parametrize(
    ("task_type", "description", "expected_priority"),
    [
        (TaskType.FEATURE, None, TaskPriority.MEDIUM),
        (TaskType.BUG, "1. Mở trang 2. Bấm nút", TaskPriority.HIGH),
        (TaskType.STORY, None, TaskPriority.MEDIUM),
    ],
)
def test_default_priority_and_common_fields(
    factory: TaskFactory, task_type: TaskType, description: str | None, expected_priority: TaskPriority
) -> None:
    task = factory.create(TaskCreate(title="X", task_type=task_type, description=description), **CTX)

    assert task.task_type == task_type
    assert task.priority == expected_priority
    assert task.status == TaskStatus.TODO
    assert (task.project_id, task.column_id, task.creator_id, task.position) == (1, 10, 7, 3)


def test_explicit_priority_overrides_default(factory: TaskFactory) -> None:
    data = TaskCreate(title="Bug nhẹ", task_type=TaskType.BUG, description="...", priority=TaskPriority.LOW)
    assert factory.create(data, **CTX).priority == TaskPriority.LOW


def test_bug_requires_description(factory: TaskFactory) -> None:
    with pytest.raises(BusinessRuleError, match="Bug phải có mô tả"):
        factory.create(TaskCreate(title="Lỗi", task_type=TaskType.BUG, description="   "), **CTX)


def test_story_gets_template_description(factory: TaskFactory) -> None:
    task = factory.create(TaskCreate(title="Đăng nhập", task_type=TaskType.STORY), **CTX)
    assert task.description == StoryTaskCreator.STORY_TEMPLATE


@pytest.mark.parametrize(
    ("child_type", "parent_type", "allowed"),
    [
        (TaskType.STORY, TaskType.STORY, False),
        (TaskType.STORY, TaskType.FEATURE, False),
        (TaskType.FEATURE, TaskType.STORY, True),
        (TaskType.FEATURE, TaskType.FEATURE, True),
        (TaskType.FEATURE, TaskType.BUG, False),
        (TaskType.BUG, TaskType.STORY, True),
        (TaskType.BUG, TaskType.FEATURE, True),
        (TaskType.BUG, TaskType.BUG, False),
    ],
)
def test_parent_type_rules(
    factory: TaskFactory, child_type: TaskType, parent_type: TaskType, allowed: bool
) -> None:
    data = TaskCreate(title="Con", task_type=child_type, description="mô tả")
    if allowed:
        task = factory.create(data, **CTX, parent=_parent(parent_type))
        assert task.parent_id == 99
    else:
        with pytest.raises(BusinessRuleError):
            factory.create(data, **CTX, parent=_parent(parent_type))


def test_factory_is_open_for_extension() -> None:
    """Đăng ký Creator mới thay thế hành vi mà không sửa TaskFactory."""

    class UrgentBugCreator(TaskCreator):
        task_type: ClassVar[TaskType] = TaskType.BUG
        default_priority: ClassVar[TaskPriority] = TaskPriority.URGENT

    factory = TaskFactory()
    factory.register(UrgentBugCreator())
    task = factory.create(TaskCreate(title="Sập server", task_type=TaskType.BUG), **CTX)
    assert task.priority == TaskPriority.URGENT
