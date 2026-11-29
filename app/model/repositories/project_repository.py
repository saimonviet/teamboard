from sqlalchemy import select
from sqlalchemy.orm import contains_eager, selectinload

from app.model.entities import Board, Project, ProjectMember
from app.model.repositories.base import BaseRepository


class ProjectRepository(BaseRepository[Project]):
    model = Project

    async def get_detail(self, project_id: int) -> Project | None:
        """Lấy dự án kèm board, các cột và thành viên (eager load — bắt buộc trong async)."""
        stmt = (
            select(Project)
            .where(Project.id == project_id)
            .options(
                selectinload(Project.board).selectinload(Board.columns),
                selectinload(Project.members).selectinload(ProjectMember.user),
            )
            # Nạp lại kể cả khi đối tượng đã có trong identity map (vd: vừa tạo trong cùng session)
            .execution_options(populate_existing=True)
        )
        return await self.session.scalar(stmt)

    async def list_memberships_of_user(self, user_id: int) -> list[ProjectMember]:
        """Các dự án mà user tham gia (dạng ProjectMember đã nạp sẵn project), mới nhất trước."""
        stmt = (
            select(ProjectMember)
            .join(ProjectMember.project)
            .where(ProjectMember.user_id == user_id)
            .options(contains_eager(ProjectMember.project))
            .order_by(Project.created_at.desc(), Project.id.desc())
        )
        return list((await self.session.scalars(stmt)).all())
