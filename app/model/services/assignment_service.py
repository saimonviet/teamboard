from abc import ABC, abstractmethod

from app.model.patterns.strategy.assignment import AssignmentAdvisor, AssignmentContext, Candidate, Recommendation
from app.model.repositories.statistics_repository import StatisticsRepository
from app.views.statistics import (
    AssignmentCandidateRead,
    AssignmentSuggestionRead,
    AutoAssignResult,
)
from app.views.task import TaskUpdate
from app.views.user import UserPublic
from app.model.services.task_service import AbstractTaskService


class AbstractAssignmentService(ABC):
    """Subject (Proxy pattern) cho gợi ý / tự động phân công."""

    @abstractmethod
    async def suggest(self, project_id: int, strategy: str) -> AssignmentSuggestionRead: ...

    @abstractmethod
    async def auto_assign(self, task_id: int, strategy: str) -> AutoAssignResult: ...


def _candidate_read(candidate: Candidate) -> AssignmentCandidateRead:
    return AssignmentCandidateRead(
        user=UserPublic(id=candidate.user_id, email=candidate.email, full_name=candidate.full_name),
        open_tasks=candidate.open_tasks,
    )


def _suggestion_read(recommendation: Recommendation) -> AssignmentSuggestionRead:
    chosen = _candidate_read(recommendation.chosen)
    return AssignmentSuggestionRead(
        strategy=recommendation.strategy,
        suggested=chosen.user,
        reason=recommendation.reason,
        ranking=[_candidate_read(c) for c in recommendation.ranking],
    )


class AssignmentService(AbstractAssignmentService):
    """Tổng hợp dữ liệu thành AssignmentContext, hỏi AssignmentAdvisor (Strategy) để chọn người.

    auto_assign() giao việc qua TaskService (không tự sửa DB) -> vẫn kiểm tra thành viên,
    vẫn phát event TaskAssigned -> người được giao nhận thông báo realtime.
    """

    def __init__(
        self,
        source: StatisticsRepository,
        advisor: AssignmentAdvisor,
        task_service: AbstractTaskService,
    ) -> None:
        self.source = source
        self.advisor = advisor
        self.task_service = task_service

    async def _context(self, project_id: int) -> AssignmentContext:
        workloads = await self.source.list_member_workloads(project_id)
        return AssignmentContext(
            candidates=[
                Candidate(user_id=w.user_id, full_name=w.full_name, email=w.email, open_tasks=w.open_tasks)
                for w in workloads
            ],
            last_assignee_id=await self.source.last_assignee_id(project_id),
        )

    async def _recommend(self, project_id: int, strategy: str) -> Recommendation:
        return self.advisor.suggest(strategy, await self._context(project_id))

    async def suggest(self, project_id: int, strategy: str) -> AssignmentSuggestionRead:
        return _suggestion_read(await self._recommend(project_id, strategy))

    async def auto_assign(self, task_id: int, strategy: str) -> AutoAssignResult:
        task = await self.task_service.get_task(task_id)
        recommendation = await self._recommend(task.project_id, strategy)
        updated = await self.task_service.update_task(
            task_id, TaskUpdate(assignee_id=recommendation.chosen.user_id)
        )
        return AutoAssignResult(suggestion=_suggestion_read(recommendation), task=updated)
