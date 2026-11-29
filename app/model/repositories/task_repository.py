from datetime import datetime

from sqlalchemy import func, or_, select
from sqlalchemy.orm import selectinload

from app.model.entities import Task, TaskStatus
from app.model.repositories.base import BaseRepository


class TaskRepository(BaseRepository[Task]):
    model = Task

    async def get_project_id(self, task_id: int) -> int | None:
        """Chỉ lấy project_id (Proxy dùng để kiểm tra quyền trên task)."""
        return await self.session.scalar(select(Task.project_id).where(Task.id == task_id))

    async def list_by_project(self, project_id: int) -> list[Task]:
        """Mọi task của dự án (kèm assignee), theo cột rồi vị trí — dùng dựng board và cây Composite."""
        stmt = (
            select(Task)
            .where(Task.project_id == project_id)
            .options(selectinload(Task.assignee))
            .order_by(Task.column_id, Task.position, Task.id)
            .execution_options(populate_existing=True)
        )
        return list((await self.session.scalars(stmt)).all())

    async def list_by_column(self, column_id: int) -> list[Task]:
        stmt = select(Task).where(Task.column_id == column_id).order_by(Task.position, Task.id)
        return list((await self.session.scalars(stmt)).all())

    async def list_child_statuses(self, parent_id: int) -> list[TaskStatus]:
        """Trạng thái các task con trực tiếp (DoneState cần để kiểm tra điều kiện vào)."""
        stmt = select(Task.status).where(Task.parent_id == parent_id)
        return list((await self.session.scalars(stmt)).all())

    async def list_due_for_reminder(self, now: datetime, until: datetime) -> list[Task]:
        """Task chưa Done, có người phụ trách, deadline trong (now, until] và chưa được nhắc cho deadline này."""
        stmt = (
            select(Task)
            .where(
                Task.deadline.is_not(None),
                Task.deadline > now,
                Task.deadline <= until,
                Task.status != TaskStatus.DONE,
                Task.assignee_id.is_not(None),
                or_(Task.deadline_reminded_for.is_(None), Task.deadline_reminded_for != Task.deadline),
            )
            .order_by(Task.deadline, Task.id)
        )
        return list((await self.session.scalars(stmt)).all())

    async def next_position(self, column_id: int) -> int:
        """Vị trí cuối cột (max + 1)."""
        current_max = await self.session.scalar(
            select(func.max(Task.position)).where(Task.column_id == column_id)
        )
        return 0 if current_max is None else current_max + 1
