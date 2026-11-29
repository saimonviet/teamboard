from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.model.entities import Comment
from app.model.repositories.base import BaseRepository


class CommentRepository(BaseRepository[Comment]):
    model = Comment

    async def get_with_author(self, comment_id: int) -> Comment | None:
        stmt = (
            select(Comment)
            .where(Comment.id == comment_id)
            .options(selectinload(Comment.author))
            .execution_options(populate_existing=True)
        )
        return await self.session.scalar(stmt)

    async def list_by_task(self, task_id: int) -> list[Comment]:
        stmt = (
            select(Comment)
            .where(Comment.task_id == task_id)
            .options(selectinload(Comment.author))
            .order_by(Comment.created_at, Comment.id)
        )
        return list((await self.session.scalars(stmt)).all())
