from abc import ABC, abstractmethod
from collections.abc import Callable
from datetime import datetime

from app.model.patterns.strategy.statistics import StatisticsCalculator, StatisticsContext
from app.model.repositories.statistics_repository import StatisticsRepository
from app.views.statistics import ChartData, StatisticsDashboard


class AbstractStatisticsService(ABC):
    """Subject (Proxy pattern) cho thống kê dự án."""

    @abstractmethod
    async def get_statistic(self, project_id: int, key: str, days: int = 14) -> ChartData: ...

    @abstractmethod
    async def get_dashboard(self, project_id: int, days: int = 14) -> StatisticsDashboard: ...


class StatisticsService(AbstractStatisticsService):
    """Dựng StatisticsContext rồi giao cho StatisticsCalculator (Context của Strategy)."""

    def __init__(
        self,
        source: StatisticsRepository,
        calculator: StatisticsCalculator,
        clock: Callable[[], datetime],
    ) -> None:
        self.source = source
        self.calculator = calculator
        self.clock = clock  # inject để test số liệu trễ hạn/theo ngày ổn định

    def _context(self, project_id: int, days: int) -> StatisticsContext:
        return StatisticsContext(project_id=project_id, now=self.clock(), days=days)

    async def get_statistic(self, project_id: int, key: str, days: int = 14) -> ChartData:
        return await self.calculator.compute(key, self.source, self._context(project_id, days))

    async def get_dashboard(self, project_id: int, days: int = 14) -> StatisticsDashboard:
        context = self._context(project_id, days)
        return StatisticsDashboard(
            project_id=project_id,
            generated_at=context.now,
            charts=await self.calculator.compute_all(self.source, context),
        )
