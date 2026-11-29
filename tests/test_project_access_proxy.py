"""Unit test cho Proxy: dùng SpyProjectService làm RealSubject giả để chứng minh
Proxy CHỈ ủy quyền khi đủ quyền, và chặn (403/404) trước khi RealSubject bị gọi."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError, PermissionDeniedError
from app.model.entities import Project, ProjectMember, ProjectRole, User
from app.model.patterns.facade import ProjectFacade
from app.model.patterns.proxy import ProjectAccessProxy, ProjectPermission, has_permission
from app.model.repositories.board_repository import BoardRepository
from app.model.repositories.member_repository import ProjectMemberRepository
from app.model.repositories.project_repository import ProjectRepository
from app.model.repositories.unit_of_work import UnitOfWork
from app.views.project import MemberAdd, MemberRoleUpdate, ProjectCreate, ProjectUpdate
from app.model.services.project_service import AbstractProjectService


class SpyProjectService(AbstractProjectService):
    """RealSubject giả: chỉ ghi lại tên phương thức được gọi."""

    def __init__(self) -> None:
        self.calls: list[str] = []

    async def get_project(self, project_id: int) -> Any:
        self.calls.append("get_project")

    async def update_project(self, project_id: int, data: ProjectUpdate) -> Any:
        self.calls.append("update_project")

    async def delete_project(self, project_id: int) -> None:
        self.calls.append("delete_project")

    async def list_members(self, project_id: int) -> Any:
        self.calls.append("list_members")

    async def add_member(self, project_id: int, data: MemberAdd) -> Any:
        self.calls.append("add_member")

    async def change_member_role(self, project_id: int, user_id: int, data: MemberRoleUpdate) -> Any:
        self.calls.append("change_member_role")

    async def remove_member(self, project_id: int, user_id: int) -> None:
        self.calls.append("remove_member")

    async def list_activity(self, project_id: int, limit: int = 50) -> Any:
        self.calls.append("list_activity")


@dataclass
class World:
    project: Project
    users: dict[str, User]  # owner, manager, member, member2, outsider
    session: AsyncSession

    def proxy_for(self, actor: str) -> tuple[ProjectAccessProxy, SpyProjectService]:
        spy = SpyProjectService()
        proxy = ProjectAccessProxy(
            spy,
            ProjectRepository(self.session),
            ProjectMemberRepository(self.session),
            self.users[actor],
        )
        return proxy, spy


@pytest.fixture
async def world(session: AsyncSession) -> World:
    users = {
        name: User(email=f"{name}@example.com", full_name=name, hashed_password="x")
        for name in ("owner", "manager", "member", "member2", "outsider")
    }
    session.add_all(users.values())
    await session.commit()

    facade = ProjectFacade(
        ProjectRepository(session),
        ProjectMemberRepository(session),
        BoardRepository(session),
        UnitOfWork(session),
    )
    project = await facade.create_project(users["owner"], ProjectCreate(name="P"))
    session.add_all(
        [
            ProjectMember(project_id=project.id, user_id=users["manager"].id, role=ProjectRole.MANAGER),
            ProjectMember(project_id=project.id, user_id=users["member"].id, role=ProjectRole.MEMBER),
            ProjectMember(project_id=project.id, user_id=users["member2"].id, role=ProjectRole.MEMBER),
        ]
    )
    await session.commit()
    return World(project=project, users=users, session=session)


Action = Callable[[ProjectAccessProxy, World], Awaitable[Any]]

ACTIONS: dict[str, Action] = {
    "view": lambda p, w: p.get_project(w.project.id),
    "update": lambda p, w: p.update_project(w.project.id, ProjectUpdate(name="X")),
    "delete": lambda p, w: p.delete_project(w.project.id),
    "list_members": lambda p, w: p.list_members(w.project.id),
    "add_member": lambda p, w: p.add_member(w.project.id, MemberAdd(email="new@example.com")),
    "add_manager": lambda p, w: p.add_member(
        w.project.id, MemberAdd(email="new@example.com", role=ProjectRole.MANAGER)
    ),
    "change_role": lambda p, w: p.change_member_role(
        w.project.id, w.users["member2"].id, MemberRoleUpdate(role=ProjectRole.MANAGER)
    ),
    "remove_member": lambda p, w: p.remove_member(w.project.id, w.users["member2"].id),
    "remove_manager": lambda p, w: p.remove_member(w.project.id, w.users["manager"].id),
}

# Ma trận phân quyền mong đợi: (actor, action) -> được phép?
ALLOWED: dict[str, set[str]] = {
    "owner": set(ACTIONS),
    "manager": {"view", "update", "list_members", "add_member", "remove_member"},
    "member": {"view", "list_members"},
    "outsider": set(),
}

MATRIX = [
    (actor, action, action in allowed)
    for actor, allowed in ALLOWED.items()
    for action in ACTIONS
    if not (actor == "manager" and action == "remove_manager")  # tự xóa chính mình: test riêng
]


@pytest.mark.parametrize(("actor", "action", "allowed"), MATRIX)
async def test_permission_matrix(world: World, actor: str, action: str, allowed: bool) -> None:
    proxy, spy = world.proxy_for(actor)

    if allowed:
        await ACTIONS[action](proxy, world)
        assert len(spy.calls) == 1, "Proxy phải ủy quyền cho RealSubject khi đủ quyền"
    else:
        with pytest.raises(PermissionDeniedError):
            await ACTIONS[action](proxy, world)
        assert spy.calls == [], "RealSubject KHÔNG được gọi khi bị từ chối"


async def test_manager_cannot_remove_another_manager_but_owner_can(world: World) -> None:
    # Biến member2 thành manager rồi để manager thử xóa
    membership = await ProjectMemberRepository(world.session).get_membership(
        world.project.id, world.users["member2"].id
    )
    assert membership is not None
    membership.role = ProjectRole.MANAGER
    await world.session.commit()

    manager_proxy, manager_spy = world.proxy_for("manager")
    with pytest.raises(PermissionDeniedError):
        await manager_proxy.remove_member(world.project.id, world.users["member2"].id)
    assert manager_spy.calls == []

    owner_proxy, owner_spy = world.proxy_for("owner")
    await owner_proxy.remove_member(world.project.id, world.users["member2"].id)
    assert owner_spy.calls == ["remove_member"]


@pytest.mark.parametrize("actor", ["manager", "member"])
async def test_any_member_can_leave_project(world: World, actor: str) -> None:
    proxy, spy = world.proxy_for(actor)
    await proxy.remove_member(world.project.id, world.users[actor].id)
    assert spy.calls == ["remove_member"]


async def test_outsider_cannot_leave_project_they_are_not_in(world: World) -> None:
    proxy, spy = world.proxy_for("outsider")
    with pytest.raises(PermissionDeniedError):
        await proxy.remove_member(world.project.id, world.users["outsider"].id)
    assert spy.calls == []


async def test_unknown_project_returns_not_found(world: World) -> None:
    proxy, spy = world.proxy_for("owner")
    with pytest.raises(NotFoundError):
        await proxy.get_project(999_999)
    assert spy.calls == []


def test_role_permission_table() -> None:
    assert all(has_permission(ProjectRole.OWNER, p) for p in ProjectPermission)
    assert not has_permission(ProjectRole.MANAGER, ProjectPermission.DELETE_PROJECT)
    assert not has_permission(ProjectRole.MANAGER, ProjectPermission.ASSIGN_ROLE)
    assert not has_permission(ProjectRole.MEMBER, ProjectPermission.UPDATE_PROJECT)
