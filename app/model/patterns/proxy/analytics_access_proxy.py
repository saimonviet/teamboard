"""
Pattern: Proxy (Protection Proxy) cho thống kê và phân công — cùng cơ chế với ProjectAccessProxy:
cùng interface với service thật, kiểm tra vai trò qua ProjectAccessChecker rồi mới ủy quyền.
"""

from app.core.exceptions import NotFoundError
from app.model.patterns.proxy.access_checker import ProjectAccessChecker
from app.model.patterns.proxy.permissions import ProjectPermission
from app.model.repositories.task_repository import TaskRepository
from app.views.statistics import AssignmentSuggestionRead, AutoAssignResult, ChartData, StatisticsDashboard
from app.model.services.assignment_service import AbstractAssignmentService
from app.model.services.statistics_service import AbstractStatisticsService


class StatisticsAccessProxy(AbstractStatisticsService):
    """Mọi thành viên dự án được xem thống kê."""

    def __init__(self, real_service: AbstractStatisticsService, checker: ProjectAccessChecker) -> None:
        self._real = real_service
        self._checker = checker

    async def get_statistic(self, project_id: int, key: str, days: int = 14) -> ChartData:
        await self._checker.ensure(project_id, ProjectPermission.VIEW_PROJECT)
        return await self._real.get_statistic(project_id, key, days)

    async def get_dashboard(self, project_id: int, days: int = 14) -> StatisticsDashboard:
        await self._checker.ensure(project_id, ProjectPermission.VIEW_PROJECT)
        return await self._real.get_dashboard(project_id, days)


class AssignmentAccessProxy(AbstractAssignmentService):
    """Xem gợi ý: thành viên; tự động giao: cần quyền sửa task."""

    def __init__(
        self,
        real_service: AbstractAssignmentService,
        checker: ProjectAccessChecker,
        task_repo: TaskRepository,
    ) -> None:
        self._real = real_service
        self._checker = checker
        self._tasks = task_repo

    async def suggest(self, project_id: int, strategy: str) -> AssignmentSuggestionRead:
        await self._checker.ensure(project_id, ProjectPermission.VIEW_PROJECT)
        return await self._real.suggest(project_id, strategy)

    async def auto_assign(self, task_id: int, strategy: str) -> AutoAssignResult:
        project_id = await self._tasks.get_project_id(task_id)
        if project_id is None:
            raise NotFoundError("Không tìm thấy task")
        await self._checker.ensure(project_id, ProjectPermission.UPDATE_TASK)
        return await self._real.auto_assign(task_id, strategy)
