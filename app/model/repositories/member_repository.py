from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.model.entities import ProjectMember
from app.model.repositories.base import BaseRepository


class ProjectMemberRepository(BaseRepository[ProjectMember]):
    model = ProjectMember

    async def get_membership(self, project_id: int, user_id: int) -> ProjectMember | None:
        """Bản ghi thành viên của user trong dự án (None nếu không phải thành viên)."""
        stmt = (
            select(ProjectMember)
            .where(ProjectMember.project_id == project_id, ProjectMember.user_id == user_id)
            .options(selectinload(ProjectMember.user))
        )
        return await self.session.scalar(stmt)

    async def list_by_project(self, project_id: int) -> list[ProjectMember]:
        stmt = (
            select(ProjectMember)
            .where(ProjectMember.project_id == project_id)
            .options(selectinload(ProjectMember.user))
            .order_by(ProjectMember.joined_at, ProjectMember.id)
        )
        return list((await self.session.scalars(stmt)).all())
