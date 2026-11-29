"""Truy vấn tổng hợp (GROUP BY / COUNT / CASE / outer join) phục vụ thống kê và gợi ý phân công.

Mọi phép tổng hợp chạy trong DB (không nạp toàn bộ task lên Python). Các Strategy thống kê
chỉ gọi những phương thức này rồi định dạng kết quả cho biểu đồ.
"""

from dataclasses import dataclass
from datetime import date, datetime

from sqlalchemy import and_, case, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.model.entities import ProjectMember, Task, TaskStatus, TaskType, User


@dataclass(frozen=True)
class MemberWorkloadRow:
    user_id: int
    full_name: str
    email: str
    open_tasks: int


def _to_date(value: date | str) -> date:
    """func.date() trả `date` trên PostgreSQL nhưng trả chuỗi 'YYYY-MM-DD' trên SQLite."""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


class StatisticsRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # ---------- Theo trạng thái / loại ----------
    async def count_by_status(self, project_id: int) -> dict[TaskStatus, int]:
        stmt = (
            select(Task.status, func.count(Task.id))
            .where(Task.project_id == project_id)
            .group_by(Task.status)
        )
        return {status: count for status, count in (await self.session.execute(stmt)).all()}

    async def count_by_type_with_done(self, project_id: int) -> list[tuple[TaskType, int, int]]:
        """(loại, tổng, số đã Done) — dùng CASE để đếm có điều kiện trong cùng một truy vấn."""
        done = func.sum(case((Task.status == TaskStatus.DONE, 1), else_=0))
        stmt = (
            select(Task.task_type, func.count(Task.id), done)
            .where(Task.project_id == project_id)
            .group_by(Task.task_type)
        )
        return [(t, int(total), int(d or 0)) for t, total, d in (await self.session.execute(stmt)).all()]

    # ---------- Theo thành viên ----------
    async def count_by_assignee_and_status(
        self, project_id: int
    ) -> list[tuple[int | None, str | None, TaskStatus, int]]:
        """(assignee_id, tên, trạng thái, số task). assignee_id None = chưa giao."""
        stmt = (
            select(Task.assignee_id, User.full_name, Task.status, func.count(Task.id))
            .outerjoin(User, User.id == Task.assignee_id)
            .where(Task.project_id == project_id)
            .group_by(Task.assignee_id, User.full_name, Task.status)
        )
        return [tuple(row) for row in (await self.session.execute(stmt)).all()]  # type: ignore[misc]

    async def list_member_workloads(self, project_id: int) -> list[MemberWorkloadRow]:
        """Mọi thành viên đang hoạt động + số task CHƯA xong đang giữ (kể cả 0, nhờ outer join).
        Thứ tự: ngày tham gia dự án (ổn định cho Round-robin)."""
        open_tasks = func.count(Task.id)
        stmt = (
            select(ProjectMember.user_id, User.full_name, User.email, open_tasks)
            .join(User, User.id == ProjectMember.user_id)
            .outerjoin(
                Task,
                and_(
                    Task.assignee_id == ProjectMember.user_id,
                    Task.project_id == ProjectMember.project_id,
                    Task.status != TaskStatus.DONE,
                ),
            )
            .where(ProjectMember.project_id == project_id, User.is_active.is_(True))
            .group_by(
                ProjectMember.id, ProjectMember.user_id, ProjectMember.joined_at, User.full_name, User.email
            )
            .order_by(ProjectMember.joined_at, ProjectMember.id)
        )
        return [
            MemberWorkloadRow(user_id=uid, full_name=name, email=email, open_tasks=int(count))
            for uid, name, email, count in (await self.session.execute(stmt)).all()
        ]

    async def last_assignee_id(self, project_id: int) -> int | None:
        """Người được giao của task (có người giao) tạo gần nhất — mốc cho Round-robin."""
        stmt = (
            select(Task.assignee_id)
            .where(Task.project_id == project_id, Task.assignee_id.is_not(None))
            .order_by(Task.created_at.desc(), Task.id.desc())
            .limit(1)
        )
        return await self.session.scalar(stmt)

    # ---------- Trễ hạn ----------
    async def list_overdue(self, project_id: int, now: datetime) -> list[Task]:
        stmt = (
            select(Task)
            .where(
                Task.project_id == project_id,
                Task.deadline.is_not(None),
                Task.deadline < now,
                Task.status != TaskStatus.DONE,
            )
            .options(selectinload(Task.assignee))
            .order_by(Task.deadline, Task.id)
        )
        return list((await self.session.scalars(stmt)).all())

    async def count_completed_late(self, project_id: int) -> int:
        stmt = select(func.count(Task.id)).where(
            Task.project_id == project_id,
            Task.status == TaskStatus.DONE,
            Task.deadline.is_not(None),
            Task.completed_at > Task.deadline,
        )
        return int(await self.session.scalar(stmt) or 0)

    # ---------- Theo thời gian ----------
    async def count_created_per_day(self, project_id: int, since: datetime) -> dict[date, int]:
        day = func.date(Task.created_at)
        stmt = (
            select(day, func.count(Task.id))
            .where(Task.project_id == project_id, Task.created_at >= since)
            .group_by(day)
        )
        return {_to_date(d): int(c) for d, c in (await self.session.execute(stmt)).all()}

    async def count_completed_per_day(self, project_id: int, since: datetime) -> dict[date, int]:
        day = func.date(Task.completed_at)
        stmt = (
            select(day, func.count(Task.id))
            .where(
                Task.project_id == project_id,
                Task.status == TaskStatus.DONE,
                Task.completed_at >= since,
            )
            .group_by(day)
        )
        return {_to_date(d): int(c) for d, c in (await self.session.execute(stmt)).all()}

    async def count_created_before(self, project_id: int, before: datetime) -> int:
        stmt = select(func.count(Task.id)).where(Task.project_id == project_id, Task.created_at < before)
        return int(await self.session.scalar(stmt) or 0)

    async def count_completed_before(self, project_id: int, before: datetime) -> int:
        stmt = select(func.count(Task.id)).where(
            Task.project_id == project_id,
            Task.status == TaskStatus.DONE,
            Task.completed_at < before,
        )
        return int(await self.session.scalar(stmt) or 0)
