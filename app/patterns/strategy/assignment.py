"""
Pattern: Strategy — gợi ý phân công
- Strategy: AssignmentStrategy — `rank(context)` sắp xếp ứng viên theo mức ưu tiên.
- Concrete Strategy: RoundRobinStrategy (xoay vòng), LeastBusyStrategy (người ít việc nhất).
- Context: AssignmentAdvisor — chọn strategy theo key, trả về gợi ý kèm lý do và bảng xếp hạng.
Lý do dùng: thuật toán chọn người có thể đổi theo nhu cầu nhóm (công bằng xoay vòng hay
cân bằng tải) mà không sửa service; thêm thuật toán mới (theo kỹ năng, theo deadline...) chỉ cần thêm lớp.

Strategy ở đây là hàm THUẦN trên dữ liệu đã tổng hợp (AssignmentContext) -> test không cần DB.
"""

from abc import ABC, abstractmethod
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import ClassVar

from app.core.exceptions import BusinessRuleError
from app.schemas.statistics import StrategyInfo


@dataclass(frozen=True)
class Candidate:
    """Một thành viên có thể được giao việc."""

    user_id: int
    full_name: str
    email: str
    open_tasks: int  # số task chưa Done đang giữ trong dự án


@dataclass(frozen=True)
class AssignmentContext:
    candidates: Sequence[Candidate]  # theo thứ tự tham gia dự án
    last_assignee_id: int | None = None  # người được giao gần nhất (cho Round-robin)


@dataclass(frozen=True)
class Recommendation:
    strategy: str
    chosen: Candidate
    reason: str
    ranking: list[Candidate]


class AssignmentStrategy(ABC):
    key: ClassVar[str]
    title: ClassVar[str]
    description: ClassVar[str]

    @abstractmethod
    def rank(self, context: AssignmentContext) -> list[Candidate]:
        """Toàn bộ ứng viên theo thứ tự ưu tiên giảm dần."""

    @abstractmethod
    def explain(self, chosen: Candidate, context: AssignmentContext) -> str: ...

    def suggest(self, context: AssignmentContext) -> Recommendation:
        ranking = self.rank(context)
        if not ranking:
            raise BusinessRuleError("Dự án chưa có thành viên nào để phân công")
        return Recommendation(self.key, ranking[0], self.explain(ranking[0], context), ranking)

    def info(self) -> StrategyInfo:
        return StrategyInfo(key=self.key, title=self.title, description=self.description)


class RoundRobinStrategy(AssignmentStrategy):
    """Xoay vòng theo thứ tự tham gia: người kế tiếp sau người được giao gần nhất."""

    key = "round_robin"
    title = "Xoay vòng (Round-robin)"
    description = "Lần lượt giao cho từng thành viên theo thứ tự tham gia dự án"

    def rank(self, context: AssignmentContext) -> list[Candidate]:
        candidates = list(context.candidates)
        ids = [c.user_id for c in candidates]
        if context.last_assignee_id not in ids:
            return candidates  # chưa giao cho ai (hoặc người đó đã rời) -> bắt đầu từ đầu
        start = ids.index(context.last_assignee_id) + 1
        return candidates[start:] + candidates[:start]

    def explain(self, chosen: Candidate, context: AssignmentContext) -> str:
        if context.last_assignee_id is None:
            return f"Bắt đầu vòng phân công với {chosen.full_name}"
        return f"Đến lượt {chosen.full_name} theo vòng xoay"


class LeastBusyStrategy(AssignmentStrategy):
    """Người đang giữ ít task chưa hoàn thành nhất; hòa thì ưu tiên người vào dự án trước."""

    key = "least_busy"
    title = "Người ít việc nhất"
    description = "Giao cho thành viên đang có ít task chưa hoàn thành nhất"

    def rank(self, context: AssignmentContext) -> list[Candidate]:
        order = {c.user_id: index for index, c in enumerate(context.candidates)}
        return sorted(context.candidates, key=lambda c: (c.open_tasks, order[c.user_id]))

    def explain(self, chosen: Candidate, context: AssignmentContext) -> str:
        return f"{chosen.full_name} đang có ít việc nhất ({chosen.open_tasks} task chưa xong)"


class AssignmentAdvisor:
    """Context: tra strategy theo key."""

    def __init__(self, strategies: Iterable[AssignmentStrategy] | None = None) -> None:
        self._strategies: dict[str, AssignmentStrategy] = {}
        for strategy in strategies or (LeastBusyStrategy(), RoundRobinStrategy()):
            self.register(strategy)

    def register(self, strategy: AssignmentStrategy) -> None:
        self._strategies[strategy.key] = strategy

    def available(self) -> list[StrategyInfo]:
        return [s.info() for s in self._strategies.values()]

    def suggest(self, key: str, context: AssignmentContext) -> Recommendation:
        strategy = self._strategies.get(key)
        if strategy is None:
            raise BusinessRuleError(
                f"Không có chiến lược phân công '{key}'", details={"available": list(self._strategies)}
            )
        return strategy.suggest(context)


default_assignment_advisor = AssignmentAdvisor()
