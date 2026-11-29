from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.model.entities import ActivityLog
from app.model.repositories.base import BaseRepository


class ActivityLogRepository(BaseRepository[ActivityLog]):
    model = ActivityLog

    async def list_by_project(self, project_id: int, limit: int = 50) -> list[ActivityLog]:
        """Nhật ký mới nhất trước, kèm thông tin người thực hiện."""
        stmt = (
            select(ActivityLog)
            .where(ActivityLog.project_id == project_id)
            .options(selectinload(ActivityLog.actor))
            .order_by(ActivityLog.created_at.desc(), ActivityLog.id.desc())
            .limit(limit)
        )
        return list((await self.session.scalars(stmt)).all())
