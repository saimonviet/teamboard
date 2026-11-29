from sqlalchemy import func, select

from app.model.entities import User
from app.model.repositories.base import BaseRepository


class UserRepository(BaseRepository[User]):
    model = User

    async def get_by_email(self, email: str) -> User | None:
        """Tìm theo email, không phân biệt hoa thường."""
        stmt = select(User).where(func.lower(User.email) == email.strip().lower())
        return await self.session.scalar(stmt)
