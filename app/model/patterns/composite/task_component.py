"""
Pattern: Composite
- Component: TaskComponent — interface chung (progress(), children(), ...).
- Leaf: TaskLeaf — task không có task con; tiến độ = 100% nếu Done, ngược lại 0%.
- Composite: TaskComposite — task cha; tiến độ = trung bình tiến độ các task con trực tiếp (đệ quy).
Lý do dùng: client (board, chi tiết task, thống kê) gọi `component.progress()` như nhau,
không cần biết task là lá hay là cây nhiều cấp.

Ví dụ: Cha có con A (Done = 100%) và con B (có 2 cháu, 1 Done = 50%) -> Cha = (100 + 50) / 2 = 75%.
"""

from abc import ABC, abstractmethod
from collections import defaultdict
from collections.abc import Iterable, Sequence

from app.model.entities import Task, TaskStatus


class TaskComponent(ABC):
    """Component: một nút trong cây task."""

    def __init__(self, task: Task) -> None:
        self.task = task

    @property
    def task_id(self) -> int:
        return self.task.id

    @property
    def is_done(self) -> bool:
        return self.task.status == TaskStatus.DONE

    @abstractmethod
    def progress(self) -> float:
        """Phần trăm hoàn thành trong khoảng [0, 100]."""

    def children(self) -> Sequence["TaskComponent"]:
        return ()

    def is_composite(self) -> bool:
        return False

    def completed_children(self) -> int:
        return sum(1 for child in self.children() if child.is_done)

    def count_descendants(self) -> int:
        return sum(1 + child.count_descendants() for child in self.children())


class TaskLeaf(TaskComponent):
    """Leaf: task không có con."""

    def progress(self) -> float:
        return 100.0 if self.is_done else 0.0


class TaskComposite(TaskComponent):
    """Composite: task cha chứa các TaskComponent con (có thể là Leaf hoặc Composite khác)."""

    def __init__(self, task: Task) -> None:
        super().__init__(task)
        self._children: list[TaskComponent] = []

    def add(self, child: TaskComponent) -> None:
        self._children.append(child)

    def remove(self, child: TaskComponent) -> None:
        self._children.remove(child)

    def children(self) -> Sequence[TaskComponent]:
        return tuple(self._children)

    def is_composite(self) -> bool:
        return True

    def progress(self) -> float:
        if not self._children:  # mất hết con -> cư xử như lá
            return 100.0 if self.is_done else 0.0
        return sum(child.progress() for child in self._children) / len(self._children)


def build_task_forest(tasks: Iterable[Task]) -> dict[int, TaskComponent]:
    """Dựng cây Composite từ danh sách task phẳng (một truy vấn, không lazy-load).

    Trả về dict task_id -> TaskComponent để tra cứu tiến độ của BẤT KỲ task nào trong O(1).
    Task có con -> TaskComposite, không có con -> TaskLeaf.
    """
    task_list = list(tasks)
    children_of: dict[int, list[Task]] = defaultdict(list)
    for task in task_list:
        if task.parent_id is not None:
            children_of[task.parent_id].append(task)

    components: dict[int, TaskComponent] = {
        task.id: TaskComposite(task) if children_of.get(task.id) else TaskLeaf(task)
        for task in task_list
    }
    for parent_id, children in children_of.items():
        parent = components.get(parent_id)
        if isinstance(parent, TaskComposite):
            for child in sorted(children, key=lambda t: (t.position, t.id)):
                parent.add(components[child.id])
    return components
