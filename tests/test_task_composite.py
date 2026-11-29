"""Unit test Composite pattern — tính % tiến độ task cha từ task con (không cần DB)."""

import pytest

from app.model.entities import Task, TaskStatus
from app.model.patterns.composite import TaskComponent, TaskComposite, TaskLeaf, build_task_forest

D, P, T = TaskStatus.DONE, TaskStatus.IN_PROGRESS, TaskStatus.TODO


def _task(task_id: int, status: TaskStatus = T, parent_id: int | None = None, position: int = 0) -> Task:
    return Task(id=task_id, title=f"Task {task_id}", status=status, parent_id=parent_id, position=position)


def test_leaf_progress_is_0_or_100() -> None:
    assert TaskLeaf(_task(1, T)).progress() == 0
    assert TaskLeaf(_task(1, P)).progress() == 0
    assert TaskLeaf(_task(1, D)).progress() == 100


def test_composite_is_average_of_children() -> None:
    parent = TaskComposite(_task(1))
    for task_id, status in ((2, D), (3, T), (4, D), (5, P)):
        parent.add(TaskLeaf(_task(task_id, status, parent_id=1)))

    assert parent.progress() == 50
    assert parent.completed_children() == 2


def test_nested_composite_example_from_docstring() -> None:
    """Cha có A (Done) và B (2 cháu, 1 Done) -> (100 + 50) / 2 = 75."""
    root = TaskComposite(_task(1))
    child_a = TaskLeaf(_task(2, D, parent_id=1))
    child_b = TaskComposite(_task(3, P, parent_id=1))
    child_b.add(TaskLeaf(_task(4, D, parent_id=3)))
    child_b.add(TaskLeaf(_task(5, T, parent_id=3)))
    root.add(child_a)
    root.add(child_b)

    assert child_b.progress() == 50
    assert root.progress() == 75
    assert root.count_descendants() == 4


def test_composite_without_children_behaves_like_leaf() -> None:
    parent = TaskComposite(_task(1, D))
    child = TaskLeaf(_task(2, T, parent_id=1))
    parent.add(child)
    assert parent.progress() == 0

    parent.remove(child)
    assert parent.progress() == 100


def test_client_treats_leaf_and_composite_uniformly() -> None:
    """Điểm cốt lõi của Composite: client không phân biệt lá hay cây."""
    composite = TaskComposite(_task(1))
    composite.add(TaskLeaf(_task(2, D, parent_id=1)))
    components: list[TaskComponent] = [TaskLeaf(_task(3, D)), composite, TaskLeaf(_task(4, T))]

    assert [c.progress() for c in components] == [100, 100, 0]


def test_build_task_forest_from_flat_list() -> None:
    tasks = [
        _task(1, P),  # gốc, có 2 con
        _task(2, D, parent_id=1, position=1),
        _task(3, P, parent_id=1, position=0),  # có 2 con
        _task(4, D, parent_id=3),
        _task(5, D, parent_id=3, position=1),
        _task(6, T),  # gốc, không con
    ]
    forest = build_task_forest(tasks)

    assert set(forest) == {1, 2, 3, 4, 5, 6}
    assert isinstance(forest[1], TaskComposite)
    assert isinstance(forest[3], TaskComposite)
    assert all(isinstance(forest[i], TaskLeaf) for i in (2, 4, 5, 6))
    # con được sắp theo position
    assert [c.task_id for c in forest[1].children()] == [3, 2]
    # 3 có 2 cháu Done -> 100; 1 = (100 + 100) / 2
    assert forest[3].progress() == 100
    assert forest[1].progress() == 100
    assert forest[6].progress() == 0


@pytest.mark.parametrize(
    ("statuses", "expected"),
    [([T, T, T], 0.0), ([D, T, T], pytest.approx(33.333, abs=0.01)), ([D, D, D], 100.0)],
)
def test_progress_values(statuses: list[TaskStatus], expected: float) -> None:
    tasks = [_task(1)] + [_task(i + 2, s, parent_id=1) for i, s in enumerate(statuses)]
    assert build_task_forest(tasks)[1].progress() == expected
