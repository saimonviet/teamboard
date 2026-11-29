"""
Pattern: State
- Context: TaskLifecycle — bọc một Task, giữ "trạng thái hiện tại" và ủy quyền việc chuyển trạng thái cho state object.
- State (trừu tượng): TaskState — định nghĩa được phép chuyển sang đâu, điều kiện vào, hành động khi vào/ra.
- Concrete State: TodoState, InProgressState, ReviewState, DoneState.
Lý do dùng: quy tắc vòng đời nằm trong từng lớp state thay vì một chuỗi if/elif rải rác ở Service;
thêm trạng thái mới (vd: Blocked) chỉ cần thêm một lớp và khai báo cạnh chuyển.

Quy trình hợp lệ:
    To Do <-> In Progress <-> Review -> Done
    Done -> Review | In Progress      (mở lại task)
    Không nhảy cóc: To Do -> Review/Done, In Progress -> Done đều bị từ chối.

Phân biệt với Command (giai đoạn sau): State QUYẾT ĐỊNH có được chuyển không;
Command ĐÓNG GÓI hành động kéo thả (để undo/redo) và hỏi State trước khi thực hiện.
"""

from abc import ABC
from collections.abc import Sequence
from typing import ClassVar

from app.core.exceptions import InvalidTransitionError
from app.model.entities import Task, TaskStatus
from app.model.entities.base import utc_now

# Thứ tự chuẩn của quy trình, dùng để sắp xếp kết quả trả về
WORKFLOW_ORDER: tuple[TaskStatus, ...] = (
    TaskStatus.TODO,
    TaskStatus.IN_PROGRESS,
    TaskStatus.REVIEW,
    TaskStatus.DONE,
)


class TaskState(ABC):
    """State trừu tượng. Các state không giữ dữ liệu riêng nên dùng chung một instance cho mọi task."""

    status: ClassVar[TaskStatus]
    allowed_targets: ClassVar[frozenset[TaskStatus]]

    def can_transition_to(self, target: TaskStatus) -> bool:
        return target == self.status or target in self.allowed_targets

    def transition_to(self, context: "TaskLifecycle", target: TaskStatus) -> None:
        """Template chung: kiểm tra cạnh chuyển -> điều kiện vào state mới -> on_exit -> đổi state -> on_enter."""
        if target == self.status:
            return  # cùng trạng thái (vd: sắp xếp lại trong cột) — không phải là chuyển trạng thái
        if target not in self.allowed_targets:
            raise InvalidTransitionError(
                f"Không thể chuyển task từ '{self.status.value}' sang '{target.value}'",
                details={
                    "from": self.status.value,
                    "to": target.value,
                    "allowed": [s.value for s in WORKFLOW_ORDER if s in self.allowed_targets],
                },
            )
        next_state = get_state(target)
        next_state.check_can_enter(context)
        self.on_exit(context)
        context.set_state(next_state)
        next_state.on_enter(context)

    # Hook mặc định: không làm gì. State con override khi cần.
    def check_can_enter(self, context: "TaskLifecycle") -> None:
        """Điều kiện để task được vào state này; vi phạm -> ném InvalidTransitionError."""

    def on_enter(self, context: "TaskLifecycle") -> None: ...

    def on_exit(self, context: "TaskLifecycle") -> None: ...


class TodoState(TaskState):
    """Việc chưa bắt đầu: chỉ có thể bắt đầu làm."""

    status = TaskStatus.TODO
    allowed_targets = frozenset({TaskStatus.IN_PROGRESS})


class InProgressState(TaskState):
    """Đang làm: có thể trả về To Do hoặc gửi Review."""

    status = TaskStatus.IN_PROGRESS
    allowed_targets = frozenset({TaskStatus.TODO, TaskStatus.REVIEW})


class ReviewState(TaskState):
    """Đang review: duyệt thì sang Done, chưa đạt thì quay lại In Progress."""

    status = TaskStatus.REVIEW
    allowed_targets = frozenset({TaskStatus.IN_PROGRESS, TaskStatus.DONE})


class DoneState(TaskState):
    """Hoàn thành: chỉ vào được khi mọi task con đã Done; có thể mở lại về Review / In Progress."""

    status = TaskStatus.DONE
    allowed_targets = frozenset({TaskStatus.REVIEW, TaskStatus.IN_PROGRESS})

    def check_can_enter(self, context: "TaskLifecycle") -> None:
        unfinished = sum(1 for s in context.subtask_statuses if s != TaskStatus.DONE)
        if unfinished:
            raise InvalidTransitionError(
                f"Còn {unfinished} task con chưa hoàn thành, chưa thể chuyển sang Done",
                details={"unfinished_subtasks": unfinished},
            )

    def on_enter(self, context: "TaskLifecycle") -> None:
        context.task.completed_at = utc_now()

    def on_exit(self, context: "TaskLifecycle") -> None:
        context.task.completed_at = None


_STATES: dict[TaskStatus, TaskState] = {
    state.status: state for state in (TodoState(), InProgressState(), ReviewState(), DoneState())
}


def get_state(status: TaskStatus) -> TaskState:
    return _STATES[status]


class TaskLifecycle:
    """Context của State pattern: mọi thay đổi trạng thái task PHẢI đi qua đây."""

    def __init__(self, task: Task, subtask_statuses: Sequence[TaskStatus] = ()) -> None:
        self.task = task
        # Trạng thái các task con trực tiếp — DoneState dùng để kiểm tra điều kiện vào
        self.subtask_statuses = tuple(subtask_statuses)
        self._state = get_state(task.status or TaskStatus.TODO)

    @property
    def state(self) -> TaskState:
        return self._state

    def set_state(self, state: TaskState) -> None:
        """Chỉ được gọi bởi các lớp TaskState."""
        self._state = state
        self.task.status = state.status

    def can_transition_to(self, target: TaskStatus) -> bool:
        return self._state.can_transition_to(target)

    def allowed_next(self) -> list[TaskStatus]:
        return [s for s in WORKFLOW_ORDER if s in self._state.allowed_targets]

    def transition_to(self, target: TaskStatus) -> None:
        self._state.transition_to(self, target)
