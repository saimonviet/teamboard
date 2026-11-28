from sqlalchemy.ext.asyncio import AsyncSession


class UnitOfWork:
    """Ranh giới transaction: Service gọi commit()/rollback() mà không cần biết tới AsyncSession.

    Các repository trong cùng request dùng chung một session (FastAPI cache dependency get_db),
    nên một lần commit lưu toàn bộ thay đổi của chúng một cách nguyên tử.
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def commit(self) -> None:
        await self._session.commit()

    async def rollback(self) -> None:
        await self._session.rollback()
