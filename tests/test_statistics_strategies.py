"""Test Strategy thống kê trên DB thật (truy vấn tổng hợp SQLAlchemy) với dữ liệu và thời điểm cố định."""

from datetime import date, datetime, timedelta, timezone
from typing import Any, ClassVar

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BusinessRuleError
from app.model.entities import (
    Project,
    ProjectMember,
    ProjectRole,
    Task,
    TaskPriority,
    TaskStatus,
    TaskType,
    User,
)
from app.model.patterns.strategy.assignment import AssignmentContext, Candidate, LeastBusyStrategy, RoundRobinStrategy
from app.model.patterns.strategy.statistics import (
    StatisticsCalculator,
    StatisticsContext,
    StatisticStrategy,
    StatusDistributionStrategy,
)
from app.model.repositories.statistics_repository import StatisticsRepository
from app.views.statistics import ChartData, SeriesDef

UTC = timezone.utc
NOW = datetime(2026, 3, 10, 12, 0, tzinfo=UTC)


def at(month: int, day: int, hour: int = 9) -> datetime:
    return datetime(2026, month, day, hour, 0, tzinfo=UTC)


@pytest.fixture
async def seeded(session: AsyncSession) -> dict[str, Any]:
    """Dự án mẫu: 3 thành viên (Chi chưa có task) + 1 cựu thành viên còn giữ task + 7 task."""
    anh = User(email="anh@example.com", full_name="Anh", hashed_password="x")
    binh = User(email="binh@example.com", full_name="Bình", hashed_password="x")
    chi = User(email="chi@example.com", full_name="Chi", hashed_password="x")
    cuu = User(email="cuu@example.com", full_name="Cựu", hashed_password="x")
    session.add_all([anh, binh, chi, cuu])
    await session.flush()
    project = Project(name="Thống kê", owner_id=anh.id)
    session.add(project)
    await session.flush()
    session.add_all(
        [
            ProjectMember(project_id=project.id, user_id=anh.id, role=ProjectRole.OWNER, joined_at=at(1, 1)),
            ProjectMember(project_id=project.id, user_id=binh.id, role=ProjectRole.MEMBER, joined_at=at(1, 2)),
            ProjectMember(project_id=project.id, user_id=chi.id, role=ProjectRole.MEMBER, joined_at=at(1, 3)),
        ]
    )

    def task(title: str, **kw: Any) -> Task:
        kw.setdefault("task_type", TaskType.FEATURE)
        kw.setdefault("priority", TaskPriority.MEDIUM)
        kw.setdefault("position", 0)
        return Task(project_id=project.id, title=title, **kw)

    session.add_all(
        [
            # trễ 2 ngày, chưa xong
            task("t1", status=TaskStatus.TODO, assignee_id=anh.id, created_at=at(3, 1), deadline=at(3, 8, 12)),
            # trễ 6 giờ, chưa xong
            task("t2", task_type=TaskType.BUG, priority=TaskPriority.HIGH, status=TaskStatus.IN_PROGRESS,
                 assignee_id=binh.id, created_at=at(3, 5), deadline=at(3, 10, 6)),
            # xong nhưng trễ hạn
            task("t3", task_type=TaskType.STORY, status=TaskStatus.DONE, assignee_id=binh.id,
                 created_at=at(3, 2), completed_at=at(3, 9, 10), deadline=at(3, 8)),
            # tạo trước cửa sổ thống kê, xong đúng hạn trong cửa sổ
            task("t4", status=TaskStatus.DONE, assignee_id=anh.id, created_at=at(2, 20),
                 completed_at=at(3, 3, 15), deadline=at(3, 5)),
            # deadline tương lai, chưa giao ai
            task("t5", status=TaskStatus.REVIEW, created_at=at(3, 10, 8), deadline=at(3, 20)),
            # giao cho cựu thành viên (task tạo gần nhất có người giao)
            task("t6", task_type=TaskType.BUG, status=TaskStatus.TODO, assignee_id=cuu.id, created_at=at(3, 9)),
            # tạo & xong trước cửa sổ
            task("t7", status=TaskStatus.DONE, assignee_id=anh.id, created_at=at(2, 10), completed_at=at(2, 24)),
        ]
    )
    await session.commit()
    return {"project": project, "anh": anh, "binh": binh, "chi": chi, "cuu": cuu}


async def _compute(session: AsyncSession, project_id: int, key: str, days: int = 14) -> ChartData:
    context = StatisticsContext(project_id=project_id, now=NOW, days=days)
    return await StatisticsCalculator().compute(key, StatisticsRepository(session), context)


async def test_status_distribution(session: AsyncSession, seeded: dict[str, Any]) -> None:
    chart = await _compute(session, seeded["project"].id, "by_status")

    assert chart.chart_type == "segmented_bar" and chart.x_key == "label"
    assert [(r["status"], r["count"], r["percent"]) for r in chart.data] == [
        ("todo", 2, 28.6),
        ("in_progress", 1, 14.3),
        ("review", 1, 14.3),
        ("done", 3, 42.9),
    ]
    assert chart.summary == {"total": 7}


async def test_member_workload(session: AsyncSession, seeded: dict[str, Any]) -> None:
    chart = await _compute(session, seeded["project"].id, "by_member")

    rows = {r["name"]: r for r in chart.data}
    assert [r["name"] for r in chart.data] == ["Anh", "Bình", "Chi", "Cựu", "Chưa giao"]
    assert (rows["Anh"]["todo"], rows["Anh"]["done"], rows["Anh"]["total"]) == (1, 2, 3)
    assert (rows["Bình"]["in_progress"], rows["Bình"]["done"], rows["Bình"]["total"]) == (1, 1, 2)
    assert rows["Chi"]["total"] == 0  # thành viên chưa có task vẫn xuất hiện
    assert rows["Chưa giao"]["review"] == 1 and rows["Chưa giao"]["user_id"] is None
    assert [s.key for s in chart.series] == ["todo", "in_progress", "review", "done"]
    assert chart.summary == {"people": 4, "unassigned": 1}


async def test_completion_rate(session: AsyncSession, seeded: dict[str, Any]) -> None:
    chart = await _compute(session, seeded["project"].id, "completion")

    assert [(r["task_type"], r["total"], r["done"], r["rate"]) for r in chart.data] == [
        ("feature", 4, 2, 50.0),
        ("bug", 2, 0, 0.0),
        ("story", 1, 1, 100.0),
    ]
    assert chart.summary == {"total": 7, "done": 3, "completion_rate": 42.9}


async def test_overdue(session: AsyncSession, seeded: dict[str, Any]) -> None:
    chart = await _compute(session, seeded["project"].id, "overdue")

    assert [(r["title"], r["days_overdue"], r["hours_overdue"], r["assignee"]) for r in chart.data] == [
        ("t1", 2, 48, "Anh"),
        ("t2", 0, 6, "Bình"),
    ]
    assert chart.summary == {"overdue_count": 2, "completed_late": 1, "by_priority": {"medium": 1, "high": 1}}


async def test_progress_timeline(session: AsyncSession, seeded: dict[str, Any]) -> None:
    chart = await _compute(session, seeded["project"].id, "timeline", days=14)

    assert len(chart.data) == 14
    assert chart.data[0]["date"] == "2026-02-25" and chart.data[-1]["date"] == "2026-03-10"
    # Trước cửa sổ: đã tạo t4, t7; đã xong t7 -> ngày đầu cộng dồn 2/1
    assert (chart.data[0]["total_created"], chart.data[0]["total_completed"]) == (2, 1)

    by_day = {r["date"]: r for r in chart.data}
    assert by_day["2026-03-03"]["completed"] == 1  # t4
    assert by_day["2026-03-09"]["created"] == 1 and by_day["2026-03-09"]["completed"] == 1  # t6 tạo, t3 xong
    assert by_day["2026-03-04"]["created"] == 0  # ngày trống vẫn có dòng
    assert chart.data[-1] == {
        "date": "2026-03-10", "created": 1, "completed": 0,
        "total_created": 7, "total_completed": 3, "open": 4,
    }
    assert chart.summary["created_in_period"] == 5 and chart.summary["completed_in_period"] == 2


async def test_timeline_window_size(session: AsyncSession, seeded: dict[str, Any]) -> None:
    chart = await _compute(session, seeded["project"].id, "timeline", days=3)
    assert [r["date"] for r in chart.data] == ["2026-03-08", "2026-03-09", "2026-03-10"]
    assert chart.data[0]["total_created"] == 5  # t1..t4, t7 đã có trước 08/03


async def test_empty_project_returns_zeroes(session: AsyncSession) -> None:
    owner = User(email="o@example.com", full_name="O", hashed_password="x")
    session.add(owner)
    await session.flush()
    project = Project(name="Trống", owner_id=owner.id)
    session.add(project)
    await session.commit()

    charts = {c.key: c for c in await StatisticsCalculator().compute_all(
        StatisticsRepository(session), StatisticsContext(project_id=project.id, now=NOW, days=7)
    )}
    assert list(charts) == ["by_status", "by_member", "completion", "overdue", "timeline"]
    assert [r["count"] for r in charts["by_status"].data] == [0, 0, 0, 0]
    assert charts["completion"].summary["completion_rate"] == 0.0
    assert charts["overdue"].data == []
    assert all(r["open"] == 0 for r in charts["timeline"].data)


async def test_workload_query_feeds_assignment_strategies(session: AsyncSession, seeded: dict[str, Any]) -> None:
    """Dữ liệu tổng hợp thật -> context cho Strategy phân công."""
    repo = StatisticsRepository(session)
    workloads = await repo.list_member_workloads(seeded["project"].id)
    assert [(w.full_name, w.open_tasks) for w in workloads] == [("Anh", 1), ("Bình", 1), ("Chi", 0)]
    last = await repo.last_assignee_id(seeded["project"].id)
    assert last == seeded["cuu"].id  # t6 là task có người giao được tạo gần nhất

    context = AssignmentContext(
        candidates=[Candidate(w.user_id, w.full_name, w.email, w.open_tasks) for w in workloads],
        last_assignee_id=last,
    )
    assert LeastBusyStrategy().suggest(context).chosen.full_name == "Chi"
    assert RoundRobinStrategy().suggest(context).chosen.full_name == "Anh"  # cựu thành viên -> về đầu vòng


# ---------- Context (StatisticsCalculator) ----------
class FakeSource:
    """Nguồn dữ liệu giả: strategy chỉ phụ thuộc Protocol, không phụ thuộc DB."""

    async def count_by_status(self, project_id: int) -> dict[TaskStatus, int]:
        return {TaskStatus.DONE: 1, TaskStatus.TODO: 3}


async def test_strategy_depends_only_on_source_protocol() -> None:
    chart = await StatusDistributionStrategy().compute(
        FakeSource(), StatisticsContext(project_id=1, now=NOW)  # type: ignore[arg-type]
    )
    assert [r["count"] for r in chart.data] == [3, 0, 0, 1]


async def test_calculator_unknown_key_and_extension() -> None:
    calculator = StatisticsCalculator()
    with pytest.raises(BusinessRuleError):
        await calculator.compute("nope", FakeSource(), StatisticsContext(project_id=1, now=NOW))  # type: ignore[arg-type]

    class DoneCount(StatisticStrategy):
        key: ClassVar[str] = "done_count"
        title: ClassVar[str] = "Số task xong"
        description: ClassVar[str] = "Ví dụ mở rộng"
        chart_type: ClassVar[Any] = "stacked_bar"

        async def compute(self, source: Any, context: StatisticsContext) -> ChartData:
            counts = await source.count_by_status(context.project_id)
            return ChartData(key=self.key, title=self.title, chart_type="stacked_bar", x_key="x",
                             series=[SeriesDef(key="y", label="y")], data=[{"x": "done", "y": counts[TaskStatus.DONE]}])

    calculator.register(DoneCount())
    chart = await calculator.compute("done_count", FakeSource(), StatisticsContext(project_id=1, now=NOW))  # type: ignore[arg-type]
    assert chart.data == [{"x": "done", "y": 1}]
    assert "done_count" in [s.key for s in calculator.available()]


def test_naive_dates_from_sqlite_are_handled() -> None:
    from app.model.repositories.statistics_repository import _to_date

    assert _to_date("2026-03-09") == date(2026, 3, 9)
    assert _to_date(date(2026, 3, 9)) == date(2026, 3, 9)
    assert _to_date(datetime(2026, 3, 9, 23, 0)) == date(2026, 3, 9)
    assert NOW - timedelta(days=1) < NOW
