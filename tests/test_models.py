"""Kiểm tra mapping ORM: quan hệ, giá trị mặc định, ràng buộc và cascade."""

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.model.entities import (
    ActivityLog,
    Board,
    BoardColumn,
    Comment,
    Label,
    Notification,
    NotificationType,
    Project,
    ProjectMember,
    ProjectRole,
    Task,
    TaskPriority,
    TaskStatus,
    TaskType,
    User,
)

DEFAULT_COLUMNS = [
    ("To Do", TaskStatus.TODO),
    ("In Progress", TaskStatus.IN_PROGRESS),
    ("Review", TaskStatus.REVIEW),
    ("Done", TaskStatus.DONE),
]


async def _seed(session: AsyncSession) -> tuple[User, Project, Board]:
    owner = User(email="owner@example.com", full_name="Owner", hashed_password="x")
    member = User(email="member@example.com", full_name="Member", hashed_password="x")
    project = Project(name="Đồ án KTPM", owner=owner)
    project.members = [
        ProjectMember(user=owner, role=ProjectRole.OWNER),
        ProjectMember(user=member),
    ]
    board = Board(name="Main board", project=project)
    board.columns = [
        BoardColumn(name=name, position=index, status=status)
        for index, (name, status) in enumerate(DEFAULT_COLUMNS)
    ]
    session.add_all([owner, member, project, board])
    await session.commit()
    return owner, project, board


async def test_user_defaults(session: AsyncSession) -> None:
    user = User(email="a@example.com", full_name="A", hashed_password="x")
    session.add(user)
    await session.commit()

    assert user.id is not None
    assert user.is_active is True
    assert user.created_at is not None


async def test_project_member_default_role_and_board_columns(session: AsyncSession) -> None:
    _, project, _ = await _seed(session)

    result = await session.execute(
        select(Project)
        .where(Project.id == project.id)
        .options(selectinload(Project.members), selectinload(Project.board).selectinload(Board.columns))
    )
    loaded = result.scalar_one()

    roles = sorted(m.role for m in loaded.members)
    assert roles == [ProjectRole.MEMBER, ProjectRole.OWNER]
    assert loaded.board is not None
    assert [c.name for c in loaded.board.columns] == ["To Do", "In Progress", "Review", "Done"]


async def test_enum_stored_as_value(session: AsyncSession) -> None:
    owner, project, board = await _seed(session)
    session.add(
        Task(project=project, column=board.columns[1], title="T", status=TaskStatus.IN_PROGRESS)
    )
    await session.commit()

    raw = await session.execute(text("SELECT status, task_type, priority FROM tasks"))
    assert raw.one() == ("in_progress", "feature", "medium")


async def test_task_parent_child_labels_and_comments(session: AsyncSession) -> None:
    owner, project, board = await _seed(session)
    label = Label(project=project, name="backend", color="#ff0000")
    parent = Task(
        project=project,
        column=board.columns[0],
        title="Xây dựng API",
        task_type=TaskType.STORY,
        priority=TaskPriority.HIGH,
        assignee=owner,
        creator=owner,
        deadline=datetime.now(timezone.utc) + timedelta(days=3),
        labels=[label],
    )
    parent.subtasks = [
        Task(project=project, column=board.columns[0], title="API đăng nhập", position=1),
        Task(project=project, column=board.columns[3], title="API dự án", status=TaskStatus.DONE, position=2),
    ]
    parent.comments = [Comment(author=owner, content="Bắt đầu thôi!")]
    session.add(parent)
    await session.commit()

    result = await session.execute(
        select(Task)
        .where(Task.id == parent.id)
        .options(
            selectinload(Task.subtasks),
            selectinload(Task.labels),
            selectinload(Task.comments),
        )
    )
    loaded = result.scalar_one()
    assert {t.title for t in loaded.subtasks} == {"API đăng nhập", "API dự án"}
    assert all(t.parent_id == parent.id for t in loaded.subtasks)
    assert [lb.name for lb in loaded.labels] == ["backend"]
    assert loaded.comments[0].content == "Bắt đầu thôi!"


async def test_project_member_unique(session: AsyncSession) -> None:
    owner, project, _ = await _seed(session)
    session.add(ProjectMember(project_id=project.id, user_id=owner.id, role=ProjectRole.MANAGER))
    with pytest.raises(IntegrityError):
        await session.commit()


async def test_deleting_parent_task_cascades_to_subtasks_in_db(session: AsyncSession) -> None:
    _, project, board = await _seed(session)
    parent = Task(project=project, column=board.columns[0], title="Cha")
    parent.subtasks = [Task(project=project, column=board.columns[0], title="Con")]
    session.add(parent)
    await session.commit()

    # Xóa bằng SQL thuần để chứng minh ON DELETE CASCADE ở mức DB hoạt động (PRAGMA foreign_keys=ON)
    await session.execute(text("DELETE FROM tasks WHERE id = :id"), {"id": parent.id})
    await session.commit()

    remaining = await session.scalar(select(func.count()).select_from(Task))
    assert remaining == 0


async def test_deleting_project_cascades_everything(session: AsyncSession) -> None:
    owner, project, board = await _seed(session)
    task = Task(project=project, column=board.columns[0], title="Task")
    session.add_all(
        [
            task,
            Label(project=project, name="bug"),
            Notification(
                user=owner,
                project_id=None,
                type=NotificationType.TASK_ASSIGNED,
                title="Bạn được giao việc",
                message="...",
            ),
            ActivityLog(project=project, actor=owner, action="project.created", entity_type="project"),
        ]
    )
    await session.commit()

    await session.execute(text("DELETE FROM projects WHERE id = :id"), {"id": project.id})
    await session.commit()

    for model in (Board, BoardColumn, Task, Label, ProjectMember, ActivityLog):
        count = await session.scalar(select(func.count()).select_from(model))
        assert count == 0, f"{model.__name__} chưa bị xóa theo dự án"
    # Notification không gắn project -> vẫn còn; user vẫn còn
    assert await session.scalar(select(func.count()).select_from(Notification)) == 1
    assert await session.scalar(select(func.count()).select_from(User)) == 2
