"""Controller thống kê & gợi ý phân công (MVC) — View trả về sẵn sàng cho Recharts."""

from fastapi import APIRouter, Query

from app.controllers.dependencies import (
    AssignmentAdvisorDep,
    AssignmentServiceDep,
    StatisticsCalculatorDep,
    StatisticsServiceDep,
)
from app.views.statistics import (
    AssignmentSuggestionRead,
    AutoAssignRequest,
    AutoAssignResult,
    ChartData,
    StatisticsDashboard,
    StrategyInfo,
)

router = APIRouter(tags=["statistics"])

DaysQuery = Query(default=14, ge=1, le=365, description="Số ngày cho thống kê theo thời gian")


# ---------- Thống kê ----------
@router.get("/statistics/strategies", response_model=list[StrategyInfo])
async def list_statistic_strategies(calculator: StatisticsCalculatorDep) -> list[StrategyInfo]:
    return calculator.available()


@router.get("/projects/{project_id}/statistics", response_model=StatisticsDashboard)
async def get_dashboard(
    project_id: int, service: StatisticsServiceDep, days: int = DaysQuery
) -> StatisticsDashboard:
    """Toàn bộ thống kê của dự án (mỗi strategy một biểu đồ)."""
    return await service.get_dashboard(project_id, days)


@router.get("/projects/{project_id}/statistics/{key}", response_model=ChartData)
async def get_statistic(
    project_id: int, key: str, service: StatisticsServiceDep, days: int = DaysQuery
) -> ChartData:
    """Một thống kê theo key: by_status | by_member | completion | overdue | timeline."""
    return await service.get_statistic(project_id, key, days)


# ---------- Gợi ý phân công ----------
@router.get("/assignment/strategies", response_model=list[StrategyInfo])
async def list_assignment_strategies(advisor: AssignmentAdvisorDep) -> list[StrategyInfo]:
    return advisor.available()


@router.get("/projects/{project_id}/assignment-suggestion", response_model=AssignmentSuggestionRead)
async def suggest_assignee(
    project_id: int,
    service: AssignmentServiceDep,
    strategy: str = Query(default="least_busy", description="least_busy | round_robin"),
) -> AssignmentSuggestionRead:
    return await service.suggest(project_id, strategy)


@router.post("/tasks/{task_id}/auto-assign", response_model=AutoAssignResult)
async def auto_assign(
    task_id: int, data: AutoAssignRequest, service: AssignmentServiceDep
) -> AutoAssignResult:
    """Giao task cho người được strategy chọn (phát TaskAssigned như giao tay)."""
    return await service.auto_assign(task_id, data.strategy)
