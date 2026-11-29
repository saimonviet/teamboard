"""Unit test cho Facade: một lời gọi tạo đủ Project + Owner + Board + 4 cột, và nguyên tử khi lỗi."""

from collections.abc import Sequence

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.model.entities import Board, BoardColumn, Project, ProjectMember, ProjectRole, TaskStatus, User
from app.model.patterns.facade import DEFAULT_COLUMNS, ProjectFacade
from app.model.repositories.board_repository import BoardRepository
from app.model.repositories.member_repository import ProjectMemberRepository
from app.model.repositories.project_repository import ProjectRepository
from app.model.repositories.unit_of_work import UnitOfWork
from app.views.project import ProjectCreate


async def _make_owner(session: AsyncSession) -> User:
    owner = User(email="owner@example.com", full_name="Owner", hashed_password="x")
    session.add(owner)
    await session.commit()
    return owner


def _facade(session: AsyncSession, board_repo: BoardRepository | None = None) -> ProjectFacade:
    return ProjectFacade(
        ProjectRepository(session),
        ProjectMemberRepository(session),
        board_repo or BoardRepository(session),
        UnitOfWork(session),
    )


async def test_create_project_builds_board_columns_and_owner(session: AsyncSession) -> None:
    owner = await _make_owner(session)

    project = await _facade(session).create_project(
        owner, ProjectCreate(name="Đồ án KTPM", description="Kanban")
    )

    assert project.id is not None
    assert project.owner_id == owner.id
    # Owner được tự động thêm làm thành viên với vai trò OWNER
    assert [(m.user_id, m.role) for m in project.members] == [(owner.id, ProjectRole.OWNER)]
    # Board + 4 cột mặc định đúng thứ tự và trạng thái
    assert project.board is not None
    assert project.board.name == "Đồ án KTPM Board"
    assert [(c.name, c.position, c.status) for c in project.board.columns] == [
        ("To Do", 0, TaskStatus.TODO),
        ("In Progress", 1, TaskStatus.IN_PROGRESS),
        ("Review", 2, TaskStatus.REVIEW),
        ("Done", 3, TaskStatus.DONE),
    ]
    assert len(DEFAULT_COLUMNS) == 4


async def test_create_project_is_persisted(session: AsyncSession) -> None:
    owner = await _make_owner(session)
    await _facade(session).create_project(owner, ProjectCreate(name="P"))
    session.expunge_all()  # bỏ cache để chắc chắn đọc lại từ DB

    assert await session.scalar(select(func.count()).select_from(Project)) == 1
    assert await session.scalar(select(func.count()).select_from(Board)) == 1
    assert await session.scalar(select(func.count()).select_from(BoardColumn)) == 4
    assert await session.scalar(select(func.count()).select_from(ProjectMember)) == 1


class _FailingBoardRepository(BoardRepository):
    """Giả lập lỗi ở bước cuối (tạo board) để kiểm tra rollback."""

    async def create_with_columns(
        self, project_id: int, name: str, columns: Sequence[tuple[str, TaskStatus]]
    ) -> Board:
        raise RuntimeError("board service down")


async def test_create_project_rolls_back_everything_on_failure(session: AsyncSession) -> None:
    owner = await _make_owner(session)
    facade = _facade(session, board_repo=_FailingBoardRepository(session))

    with pytest.raises(RuntimeError):
        await facade.create_project(owner, ProjectCreate(name="Sẽ lỗi"))

    # Project và ProjectMember đã flush trước đó cũng phải bị hủy
    assert await session.scalar(select(func.count()).select_from(Project)) == 0
    assert await session.scalar(select(func.count()).select_from(ProjectMember)) == 0
