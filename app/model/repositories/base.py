"""
Pattern: Repository
- BaseRepository[ModelT]: thao tác CRUD chung cho một entity.
- Các repository con (UserRepository, ProjectRepository...): thêm truy vấn riêng của entity.
Lý do dùng: Service chỉ làm việc với "kho đối tượng" thay vì viết SQL/ORM trực tiếp,
nên đổi DB hoặc cách truy vấn không ảnh hưởng tầng nghiệp vụ, và dễ thay bằng bản giả khi test.

Repository chỉ flush (để có id), KHÔNG commit — quyết định commit thuộc về Service/Facade qua UnitOfWork.
"""

from typing import Generic, TypeVar

from sqlalchemy import exists, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.model.entities.base import Base

ModelT = TypeVar("ModelT", bound=Base)


class BaseRepository(Generic[ModelT]):
    """Repository tổng quát cho một entity SQLAlchemy."""

    model: type[ModelT]

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get(self, entity_id: int) -> ModelT | None:
        return await self.session.get(self.model, entity_id)

    async def exists(self, entity_id: int) -> bool:
        stmt = select(exists().where(self.model.id == entity_id))  # type: ignore[attr-defined]
        return bool(await self.session.scalar(stmt))

    async def add(self, entity: ModelT) -> ModelT:
        self.session.add(entity)
        await self.session.flush()
        return entity

    async def delete(self, entity: ModelT) -> None:
        await self.session.delete(entity)
        await self.session.flush()
