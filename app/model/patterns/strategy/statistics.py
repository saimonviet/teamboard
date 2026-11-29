"""
Pattern: Strategy — cách tính thống kê
- Strategy: StatisticStrategy — interface `compute(source, context) -> ChartData`.
- Concrete Strategy: StatusDistributionStrategy, MemberWorkloadStrategy, CompletionRateStrategy,
  OverdueStrategy, ProgressTimelineStrategy — mỗi cách tính là một lớp riêng.
- Context: StatisticsCalculator — tra strategy theo `key` và chạy; client chỉ cần biết tên thống kê.
Lý do dùng: thêm một loại biểu đồ = thêm một lớp + register(), không sửa service/router.
Tất cả strategy trả cùng định dạng ChartData nên frontend vẽ bằng một component chung.

Phân vai: phép tổng hợp chạy trong DB (StatisticsSource = StatisticsRepository); strategy lo
"điền đủ hạng mục còn thiếu, tính tỉ lệ, cộng dồn theo ngày, định dạng cho biểu đồ".
"""

from abc import ABC, abstractmethod
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from typing import Any, ClassVar, Protocol

from app.core.exceptions import BusinessRuleError
from app.model.entities import Task, TaskStatus, TaskType
from app.model.entities.enums import TASK_STATUS_LABELS, TASK_TYPE_LABELS
from app.model.patterns.state import WORKFLOW_ORDER
from app.views.statistics import ChartData, ChartType, SeriesDef, StrategyInfo

UNASSIGNED_LABEL = "Chưa giao"


class StatisticsSource(Protocol):
    """Nguồn dữ liệu tổng hợp mà strategy cần (StatisticsRepository đáp ứng interface này)."""

    async def count_by_status(self, project_id: int) -> dict[TaskStatus, int]: ...

    async def count_by_type_with_done(self, project_id: int) -> list[tuple[TaskType, int, int]]: ...

    async def count_by_assignee_and_status(
        self, project_id: int
    ) -> list[tuple[int | None, str | None, TaskStatus, int]]: ...

    async def list_member_workloads(self, project_id: int) -> Any: ...

    async def list_overdue(self, project_id: int, now: datetime) -> list[Task]: ...

    async def count_completed_late(self, project_id: int) -> int: ...

    async def count_created_per_day(self, project_id: int, since: datetime) -> dict[date, int]: ...

    async def count_completed_per_day(self, project_id: int, since: datetime) -> dict[date, int]: ...

    async def count_created_before(self, project_id: int, before: datetime) -> int: ...

    async def count_completed_before(self, project_id: int, before: datetime) -> int: ...


@dataclass(frozen=True)
class StatisticsContext:
    project_id: int
    now: datetime
    days: int = 14  # độ dài cửa sổ cho thống kê theo thời gian


def _percent(part: int, total: int) -> float:
    return round(part * 100 / total, 1) if total else 0.0


def _as_utc(value: datetime) -> datetime:
    """SQLite trả datetime không múi giờ (đã lưu theo UTC) -> gắn lại UTC để so sánh."""
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


class StatisticStrategy(ABC):
    """Strategy: một cách tính thống kê cho dự án."""

    key: ClassVar[str]
    title: ClassVar[str]
    description: ClassVar[str]
    chart_type: ClassVar[ChartType]

    @abstractmethod
    async def compute(self, source: StatisticsSource, context: StatisticsContext) -> ChartData: ...

    def info(self) -> StrategyInfo:
        return StrategyInfo(key=self.key, title=self.title, description=self.description)


class StatusDistributionStrategy(StatisticStrategy):
    """Số task theo trạng thái (đủ 4 trạng thái, kể cả khi = 0) — thanh phân đoạn phần-của-tổng."""

    key = "by_status"
    title = "Task theo trạng thái"
    description = "Số lượng và tỉ lệ task ở từng cột To Do / In Progress / Review / Done"
    chart_type = "segmented_bar"

    async def compute(self, source: StatisticsSource, context: StatisticsContext) -> ChartData:
        counts = await source.count_by_status(context.project_id)
        total = sum(counts.values())
        data = [
            {
                "status": status.value,
                "label": TASK_STATUS_LABELS[status],
                "count": counts.get(status, 0),
                "percent": _percent(counts.get(status, 0), total),
            }
            for status in WORKFLOW_ORDER
        ]
        return ChartData(
            key=self.key, title=self.title, chart_type=self.chart_type, x_key="label",
            series=[SeriesDef(key="count", label="Số task")], data=data, summary={"total": total},
        )


class MemberWorkloadStrategy(StatisticStrategy):
    """Task theo thành viên, tách theo trạng thái — biểu đồ cột chồng."""

    key = "by_member"
    title = "Task theo thành viên"
    description = "Mỗi thành viên đang giữ bao nhiêu task ở từng trạng thái (gồm cả người chưa có task)"
    chart_type = "stacked_bar"

    async def compute(self, source: StatisticsSource, context: StatisticsContext) -> ChartData:
        rows: dict[int | None, dict[str, Any]] = {}

        def row_for(user_id: int | None, name: str | None) -> dict[str, Any]:
            if user_id not in rows:
                rows[user_id] = {
                    "user_id": user_id,
                    "name": name or UNASSIGNED_LABEL,
                    **{status.value: 0 for status in WORKFLOW_ORDER},
                    "total": 0,
                }
            return rows[user_id]

        # Thành viên hiện tại trước (giữ thứ tự tham gia), kể cả người chưa có task
        for member in await source.list_member_workloads(context.project_id):
            row_for(member.user_id, member.full_name)

        for user_id, name, status, count in await source.count_by_assignee_and_status(context.project_id):
            row = row_for(user_id, name)  # gồm cả cựu thành viên vẫn còn giữ task
            row[status.value] += count
            row["total"] += count

        # "Chưa giao" luôn đứng cuối nếu có
        data = [r for uid, r in rows.items() if uid is not None] + (
            [rows[None]] if None in rows else []
        )
        return ChartData(
            key=self.key, title=self.title, chart_type=self.chart_type, x_key="name",
            series=[SeriesDef(key=s.value, label=TASK_STATUS_LABELS[s]) for s in WORKFLOW_ORDER],
            data=data,
            summary={
                # số người có trong biểu đồ: thành viên hiện tại + cựu thành viên còn giữ task
                "people": sum(1 for uid in rows if uid is not None),
                "unassigned": rows[None]["total"] if None in rows else 0,
            },
        )


class CompletionRateStrategy(StatisticStrategy):
    """Tỉ lệ hoàn thành tổng và theo loại task."""

    key = "completion"
    title = "Tỉ lệ hoàn thành"
    description = "Phần trăm task đã Done, tổng thể và theo Feature / Bug / Story"
    chart_type = "meter_list"

    async def compute(self, source: StatisticsSource, context: StatisticsContext) -> ChartData:
        by_type = {t: (total, done) for t, total, done in await source.count_by_type_with_done(context.project_id)}
        data = []
        for task_type in TaskType:
            total, done = by_type.get(task_type, (0, 0))
            data.append(
                {
                    "task_type": task_type.value,
                    "label": TASK_TYPE_LABELS[task_type],
                    "total": total,
                    "done": done,
                    "rate": _percent(done, total),
                }
            )
        total = sum(row["total"] for row in data)
        done = sum(row["done"] for row in data)
        return ChartData(
            key=self.key, title=self.title, chart_type=self.chart_type, x_key="label",
            series=[SeriesDef(key="rate", label="% hoàn thành")], data=data,
            summary={"total": total, "done": done, "completion_rate": _percent(done, total)},
        )


class OverdueStrategy(StatisticStrategy):
    """Danh sách task trễ hạn (deadline đã qua, chưa Done), trễ lâu nhất trước — dạng bảng."""

    key = "overdue"
    title = "Task trễ hạn"
    description = "Task quá deadline mà chưa hoàn thành, kèm số ngày trễ; và số task đã xong nhưng trễ"
    chart_type = "table"

    async def compute(self, source: StatisticsSource, context: StatisticsContext) -> ChartData:
        tasks = await source.list_overdue(context.project_id, context.now)
        data = []
        for task in tasks:
            assert task.deadline is not None
            late = context.now - _as_utc(task.deadline)
            data.append(
                {
                    "task_id": task.id,
                    "title": task.title,
                    "status": task.status.value,
                    "priority": task.priority.value,
                    "assignee": task.assignee.full_name if task.assignee else UNASSIGNED_LABEL,
                    "deadline": _as_utc(task.deadline).isoformat(),
                    "days_overdue": late.days,
                    "hours_overdue": int(late.total_seconds() // 3600),
                }
            )
        by_priority: dict[str, int] = {}
        for row in data:
            by_priority[row["priority"]] = by_priority.get(row["priority"], 0) + 1
        return ChartData(
            key=self.key, title=self.title, chart_type=self.chart_type, x_key="title",
            series=[SeriesDef(key="days_overdue", label="Số ngày trễ")], data=data,
            summary={
                "overdue_count": len(data),
                "completed_late": await source.count_completed_late(context.project_id),
                "by_priority": by_priority,
            },
        )


class ProgressTimelineStrategy(StatisticStrategy):
    """Tiến độ theo thời gian (burn-up): task tạo mới / hoàn thành mỗi ngày và cộng dồn."""

    key = "timeline"
    title = "Tiến độ theo thời gian"
    description = "Số task tạo và hoàn thành theo ngày, đường cộng dồn và số task còn mở"
    chart_type = "line"

    async def compute(self, source: StatisticsSource, context: StatisticsContext) -> ChartData:
        last_day = context.now.astimezone(timezone.utc).date()
        first_day = last_day - timedelta(days=context.days - 1)
        since = datetime.combine(first_day, time.min, tzinfo=timezone.utc)

        created = await source.count_created_per_day(context.project_id, since)
        completed = await source.count_completed_per_day(context.project_id, since)
        cumulative_created = await source.count_created_before(context.project_id, since)
        cumulative_completed = await source.count_completed_before(context.project_id, since)

        data = []
        for offset in range(context.days):  # điền đủ mọi ngày, ngày không có dữ liệu = 0
            day = first_day + timedelta(days=offset)
            cumulative_created += created.get(day, 0)
            cumulative_completed += completed.get(day, 0)
            data.append(
                {
                    "date": day.isoformat(),
                    "created": created.get(day, 0),
                    "completed": completed.get(day, 0),
                    "total_created": cumulative_created,
                    "total_completed": cumulative_completed,
                    "open": cumulative_created - cumulative_completed,
                }
            )
        return ChartData(
            key=self.key, title=self.title, chart_type=self.chart_type, x_key="date",
            series=[
                SeriesDef(key="total_created", label="Tổng task"),
                SeriesDef(key="total_completed", label="Đã hoàn thành"),
                SeriesDef(key="open", label="Còn mở"),
            ],
            data=data,
            summary={
                "from": first_day.isoformat(),
                "to": last_day.isoformat(),
                "created_in_period": sum(r["created"] for r in data),
                "completed_in_period": sum(r["completed"] for r in data),
            },
        )


class StatisticsCalculator:
    """Context: giữ bảng strategy theo key, chạy một hoặc nhiều strategy."""

    def __init__(self, strategies: Iterable[StatisticStrategy] | None = None) -> None:
        self._strategies: dict[str, StatisticStrategy] = {}
        for strategy in strategies or (
            StatusDistributionStrategy(),
            MemberWorkloadStrategy(),
            CompletionRateStrategy(),
            OverdueStrategy(),
            ProgressTimelineStrategy(),
        ):
            self.register(strategy)

    def register(self, strategy: StatisticStrategy) -> None:
        self._strategies[strategy.key] = strategy

    def available(self) -> list[StrategyInfo]:
        return [s.info() for s in self._strategies.values()]

    def get(self, key: str) -> StatisticStrategy:
        strategy = self._strategies.get(key)
        if strategy is None:
            raise BusinessRuleError(
                f"Không có thống kê '{key}'", details={"available": list(self._strategies)}
            )
        return strategy

    async def compute(self, key: str, source: StatisticsSource, context: StatisticsContext) -> ChartData:
        return await self.get(key).compute(source, context)

    async def compute_all(self, source: StatisticsSource, context: StatisticsContext) -> list[ChartData]:
        return [await s.compute(source, context) for s in self._strategies.values()]


default_statistics_calculator = StatisticsCalculator()
