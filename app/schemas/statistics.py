from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel

from app.schemas.task import TaskDetail
from app.schemas.user import UserPublic

# segmented_bar: một thanh chia đoạn (phần-của-tổng, <= 6 phần) — thay cho biểu đồ tròn
# meter_list: mỗi hàng một tỉ lệ so với tổng của chính hàng đó
ChartType = Literal["segmented_bar", "meter_list", "stacked_bar", "line", "table"]


class SeriesDef(BaseModel):
    """Một chuỗi dữ liệu trên biểu đồ: `key` là tên trường trong mỗi dòng `data`."""

    key: str
    label: str


class ChartData(BaseModel):
    """Dữ liệu sẵn sàng cho Recharts: `data` là mảng object, `x_key` là trục X / nhãn,
    `series` liệt kê các trường cần vẽ."""

    key: str
    title: str
    chart_type: ChartType
    x_key: str
    series: list[SeriesDef]
    data: list[dict[str, Any]]
    summary: dict[str, Any] = {}


class StatisticsDashboard(BaseModel):
    project_id: int
    generated_at: datetime
    charts: list[ChartData]


class StrategyInfo(BaseModel):
    key: str
    title: str
    description: str


# ---------- Gợi ý phân công ----------
class AssignmentCandidateRead(BaseModel):
    user: UserPublic
    open_tasks: int


class AssignmentSuggestionRead(BaseModel):
    strategy: str
    suggested: UserPublic
    reason: str
    ranking: list[AssignmentCandidateRead]  # thứ tự ưu tiên theo strategy


class AutoAssignRequest(BaseModel):
    strategy: str = "least_busy"


class AutoAssignResult(BaseModel):
    suggestion: AssignmentSuggestionRead
    task: TaskDetail
