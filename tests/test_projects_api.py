"""Test end-to-end qua HTTP: Router -> Proxy -> Service -> Repository -> DB."""

from typing import Any

import pytest
from httpx import AsyncClient

from tests.conftest import AuthUser, RegisterUser


@pytest.fixture
async def team(client: AsyncClient, register_user: RegisterUser) -> dict[str, Any]:
    """Owner tạo dự án, mời 1 Manager và 1 Member; có thêm 1 người ngoài."""
    owner = await register_user("owner@example.com")
    manager = await register_user("manager@example.com")
    member = await register_user("member@example.com")
    outsider = await register_user("outsider@example.com")

    response = await client.post(
        "/api/projects", json={"name": "Đồ án", "description": "Kanban"}, headers=owner.headers
    )
    assert response.status_code == 201, response.text
    project_id = response.json()["id"]

    for user, role in ((manager, "manager"), (member, "member")):
        r = await client.post(
            f"/api/projects/{project_id}/members",
            json={"email": user.email, "role": role},
            headers=owner.headers,
        )
        assert r.status_code == 201, r.text

    return {
        "project_id": project_id,
        "owner": owner,
        "manager": manager,
        "member": member,
        "outsider": outsider,
    }


async def test_create_project_returns_board_with_default_columns(
    client: AsyncClient, register_user: RegisterUser
) -> None:
    owner = await register_user("o@example.com")
    response = await client.post("/api/projects", json={"name": "P1"}, headers=owner.headers)

    assert response.status_code == 201
    body = response.json()
    assert [c["name"] for c in body["board"]["columns"]] == ["To Do", "In Progress", "Review", "Done"]
    assert [c["status"] for c in body["board"]["columns"]] == ["todo", "in_progress", "review", "done"]
    assert body["members"][0]["user"]["id"] == owner.id
    assert body["members"][0]["role"] == "owner"


async def test_create_project_requires_login(client: AsyncClient) -> None:
    response = await client.post("/api/projects", json={"name": "P"})
    assert response.status_code == 401


async def test_list_my_projects_shows_my_role(client: AsyncClient, team: dict[str, Any]) -> None:
    for name, role in (("owner", "owner"), ("manager", "manager"), ("member", "member")):
        response = await client.get("/api/projects", headers=team[name].headers)
        assert response.status_code == 200
        assert [(p["id"], p["my_role"]) for p in response.json()] == [(team["project_id"], role)]

    response = await client.get("/api/projects", headers=team["outsider"].headers)
    assert response.json() == []


async def test_view_permissions(client: AsyncClient, team: dict[str, Any]) -> None:
    pid = team["project_id"]
    for name in ("owner", "manager", "member"):
        response = await client.get(f"/api/projects/{pid}", headers=team[name].headers)
        assert response.status_code == 200
        assert len(response.json()["members"]) == 3

    response = await client.get(f"/api/projects/{pid}", headers=team["outsider"].headers)
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "permission_denied"

    response = await client.get("/api/projects/99999", headers=team["owner"].headers)
    assert response.status_code == 404


async def test_update_permissions(client: AsyncClient, team: dict[str, Any]) -> None:
    pid = team["project_id"]
    denied = await client.patch(f"/api/projects/{pid}", json={"name": "X"}, headers=team["member"].headers)
    assert denied.status_code == 403

    ok = await client.patch(
        f"/api/projects/{pid}", json={"description": "Mô tả mới"}, headers=team["manager"].headers
    )
    assert ok.status_code == 200
    assert ok.json()["description"] == "Mô tả mới"
    assert ok.json()["name"] == "Đồ án"  # PATCH không đụng trường không gửi

    invalid = await client.patch(f"/api/projects/{pid}", json={"name": None}, headers=team["owner"].headers)
    assert invalid.status_code == 422


async def test_delete_only_owner(client: AsyncClient, team: dict[str, Any]) -> None:
    pid = team["project_id"]
    for name in ("manager", "member"):
        response = await client.delete(f"/api/projects/{pid}", headers=team[name].headers)
        assert response.status_code == 403

    response = await client.delete(f"/api/projects/{pid}", headers=team["owner"].headers)
    assert response.status_code == 204
    response = await client.get(f"/api/projects/{pid}", headers=team["owner"].headers)
    assert response.status_code == 404


async def test_add_member_rules(
    client: AsyncClient, team: dict[str, Any], register_user: RegisterUser
) -> None:
    pid = team["project_id"]
    newbie: AuthUser = await register_user("newbie@example.com")
    url = f"/api/projects/{pid}/members"

    # Member không được mời
    r = await client.post(url, json={"email": newbie.email}, headers=team["member"].headers)
    assert r.status_code == 403
    # Manager không được mời với vai trò Manager
    r = await client.post(url, json={"email": newbie.email, "role": "manager"}, headers=team["manager"].headers)
    assert r.status_code == 403
    # Manager mời Member: OK
    r = await client.post(url, json={"email": newbie.email}, headers=team["manager"].headers)
    assert r.status_code == 201
    assert r.json()["role"] == "member"
    # Trùng thành viên
    r = await client.post(url, json={"email": newbie.email}, headers=team["owner"].headers)
    assert r.status_code == 409
    # Email chưa đăng ký
    r = await client.post(url, json={"email": "nobody@example.com"}, headers=team["owner"].headers)
    assert r.status_code == 404
    # Không thể thêm Owner thứ hai
    r = await client.post(url, json={"email": team["outsider"].email, "role": "owner"}, headers=team["owner"].headers)
    assert r.status_code == 400


async def test_change_role_rules(client: AsyncClient, team: dict[str, Any]) -> None:
    pid = team["project_id"]
    member_url = f"/api/projects/{pid}/members/{team['member'].id}"

    r = await client.patch(member_url, json={"role": "manager"}, headers=team["manager"].headers)
    assert r.status_code == 403

    r = await client.patch(member_url, json={"role": "manager"}, headers=team["owner"].headers)
    assert r.status_code == 200
    assert r.json()["role"] == "manager"

    owner_url = f"/api/projects/{pid}/members/{team['owner'].id}"
    r = await client.patch(owner_url, json={"role": "member"}, headers=team["owner"].headers)
    assert r.status_code == 400


async def test_remove_member_rules(client: AsyncClient, team: dict[str, Any]) -> None:
    pid = team["project_id"]
    base = f"/api/projects/{pid}/members"

    # Manager không xóa được Owner
    r = await client.delete(f"{base}/{team['owner'].id}", headers=team["manager"].headers)
    assert r.status_code == 403
    # Owner không thể tự rời dự án
    r = await client.delete(f"{base}/{team['owner'].id}", headers=team["owner"].headers)
    assert r.status_code == 400
    # Manager xóa Member: OK -> Member mất quyền xem
    r = await client.delete(f"{base}/{team['member'].id}", headers=team["manager"].headers)
    assert r.status_code == 204
    r = await client.get(f"/api/projects/{pid}", headers=team["member"].headers)
    assert r.status_code == 403
    # Manager tự rời dự án
    r = await client.delete(f"{base}/{team['manager'].id}", headers=team["manager"].headers)
    assert r.status_code == 204

    r = await client.get(base, headers=team["owner"].headers)
    assert [m["role"] for m in r.json()] == ["owner"]
