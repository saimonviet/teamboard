from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.model.entities import Board, BoardColumn, TaskStatus
from app.model.repositories.base import BaseRepository


class BoardRepository(BaseRepository[Board]):
    model = Board

    async def create_with_columns(
        self,
        project_id: int,
        name: str,
        columns: Sequence[tuple[str, TaskStatus]],
    ) -> Board:
        """Tạo board cùng các cột theo đúng thứ tự truyền vào (position = 0, 1, 2...)."""
        board = Board(project_id=project_id, name=name)
        board.columns = [
            BoardColumn(name=column_name, position=index, status=status)
            for index, (column_name, status) in enumerate(columns)
        ]
        return await self.add(board)

    async def get_by_project(self, project_id: int) -> Board | None:
        """Board của dự án kèm các cột (đã sắp theo position)."""
        stmt = (
            select(Board)
            .where(Board.project_id == project_id)
            .options(selectinload(Board.columns))
        )
        return await self.session.scalar(stmt)

    async def get_column(self, column_id: int) -> BoardColumn | None:
        return await self.session.get(BoardColumn, column_id)

    async def first_column_with_status(self, board_id: int, status: TaskStatus) -> BoardColumn | None:
        stmt = (
            select(BoardColumn)
            .where(BoardColumn.board_id == board_id, BoardColumn.status == status)
            .order_by(BoardColumn.position)
            .limit(1)
        )
        return await self.session.scalar(stmt)
