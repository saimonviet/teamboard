"""Unit test Strategy gợi ý phân công — hàm thuần, không cần DB."""

from typing import ClassVar

import pytest

from app.core.exceptions import BusinessRuleError
from app.model.patterns.strategy.assignment import (
    AssignmentAdvisor,
    AssignmentContext,
    AssignmentStrategy,
    Candidate,
    LeastBusyStrategy,
    RoundRobinStrategy,
)


def _c(user_id: int, open_tasks: int = 0) -> Candidate:
    return Candidate(user_id=user_id, full_name=f"U{user_id}", email=f"u{user_id}@example.com", open_tasks=open_tasks)


# Thứ tự tham gia: 1, 2, 3, 4
TEAM = [_c(1, open_tasks=3), _c(2, open_tasks=1), _c(3, open_tasks=5), _c(4, open_tasks=1)]


def _ids(candidates: list[Candidate]) -> list[int]:
    return [c.user_id for c in candidates]


# ---------- Least busy ----------
def test_least_busy_picks_fewest_open_tasks_with_join_order_tiebreak() -> None:
    result = LeastBusyStrategy().suggest(AssignmentContext(candidates=TEAM))
    assert result.chosen.user_id == 2  # 2 và 4 cùng 1 task, 2 vào trước
    assert _ids(result.ranking) == [2, 4, 1, 3]
    assert result.reason == "U2 đang có ít việc nhất (1 task chưa xong)"


def test_least_busy_ignores_round_robin_history() -> None:
    result = LeastBusyStrategy().suggest(AssignmentContext(candidates=TEAM, last_assignee_id=1))
    assert result.chosen.user_id == 2


# ---------- Round robin ----------
@pytest.mark.parametrize(
    ("last_assignee", "expected_order"),
    [
        (None, [1, 2, 3, 4]),  # chưa giao ai -> bắt đầu từ người đầu tiên
        (2, [3, 4, 1, 2]),  # người kế tiếp sau 2
        (4, [1, 2, 3, 4]),  # hết vòng -> quay lại đầu
        (99, [1, 2, 3, 4]),  # người giao gần nhất đã rời dự án
    ],
)
def test_round_robin_rotation(last_assignee: int | None, expected_order: list[int]) -> None:
    result = RoundRobinStrategy().suggest(AssignmentContext(candidates=TEAM, last_assignee_id=last_assignee))
    assert _ids(result.ranking) == expected_order
    assert result.chosen.user_id == expected_order[0]


def test_round_robin_cycles_through_everyone_regardless_of_workload() -> None:
    strategy, last, picked = RoundRobinStrategy(), None, []
    for _ in range(6):
        choice = strategy.suggest(AssignmentContext(candidates=TEAM, last_assignee_id=last)).chosen
        picked.append(choice.user_id)
        last = choice.user_id
    assert picked == [1, 2, 3, 4, 1, 2]


def test_round_robin_explanations() -> None:
    first = RoundRobinStrategy().suggest(AssignmentContext(candidates=TEAM))
    assert first.reason == "Bắt đầu vòng phân công với U1"
    nxt = RoundRobinStrategy().suggest(AssignmentContext(candidates=TEAM, last_assignee_id=1))
    assert nxt.reason == "Đến lượt U2 theo vòng xoay"


# ---------- Chung ----------
def test_strategies_are_interchangeable_on_same_context() -> None:
    context = AssignmentContext(candidates=TEAM, last_assignee_id=2)
    choices = {s.key: s.suggest(context).chosen.user_id for s in (LeastBusyStrategy(), RoundRobinStrategy())}
    assert choices == {"least_busy": 2, "round_robin": 3}


@pytest.mark.parametrize("strategy", [LeastBusyStrategy(), RoundRobinStrategy()])
def test_no_candidates_raises(strategy: AssignmentStrategy) -> None:
    with pytest.raises(BusinessRuleError):
        strategy.suggest(AssignmentContext(candidates=[]))


def test_advisor_selects_strategy_by_key_and_rejects_unknown() -> None:
    advisor = AssignmentAdvisor()
    assert [s.key for s in advisor.available()] == ["least_busy", "round_robin"]
    assert advisor.suggest("round_robin", AssignmentContext(candidates=TEAM)).strategy == "round_robin"

    with pytest.raises(BusinessRuleError) as exc_info:
        advisor.suggest("random", AssignmentContext(candidates=TEAM))
    assert exc_info.value.details == {"available": ["least_busy", "round_robin"]}


def test_advisor_is_open_for_new_strategies() -> None:
    class MostExperienced(AssignmentStrategy):
        """Ví dụ mở rộng: ưu tiên người vào dự án sớm nhất, bất kể tải."""

        key: ClassVar[str] = "senior_first"
        title: ClassVar[str] = "Thâm niên"
        description: ClassVar[str] = "Người vào dự án sớm nhất"

        def rank(self, context: AssignmentContext) -> list[Candidate]:
            return list(context.candidates)

        def explain(self, chosen: Candidate, context: AssignmentContext) -> str:
            return "thâm niên"

    advisor = AssignmentAdvisor()
    advisor.register(MostExperienced())
    assert advisor.suggest("senior_first", AssignmentContext(candidates=TEAM)).chosen.user_id == 1
