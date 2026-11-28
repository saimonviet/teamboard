"""Test end-to-end cho Board, Task, di chuyển (State) và tiến độ (Composite) qua HTTP."""

from dataclasses import dataclass
from typing import Any

import pytest
from httpx import AsyncClient

from tests.conftest import AuthUser, RegisterUser


@dataclass
class Ctx:
    client: AsyncClient
    project_id: int
    columns: dict[str, int]  # status -> column_id
    owner: AuthUser
    member: AuthUser
    outsider: AuthUser

    async def create_task(self, user: AuthUser | None = None, **payload: Any) -> dict[str, Any]:
        payload.setdefault("title", "Task")
        r = await self.client.post(
            f"/api/projects/{self.project_id}/tasks", json=payload, headers=(user or self.owner).headers
        )
        assert r.status_code == 201, r.text
        return r.json()

    async def move(self, task_id: int, status: str, position: int = 0, user: AuthUser | None = None):  # type: ignore[no-untyped-def]
        return await self.client.post(
            f"/api/tasks/{task_id}/move",
            json={"column_id": self.columns[status], "position": position},
            headers=(user or self.owner).headers,
        )

    async def board(self, user: AuthUser | None = None) -> dict[str, Any]:
        r = await self.client.get(f"/api/projects/{self.project_id}/board", headers=(user or self.owner).headers)
        assert r.status_code == 200, r.text
        return r.json()

    async def column_titles(self, status: str) -> list[str]:
        board = await self.board()
        column = next(c for c in board["columns"] if c["status"] == status)
        return [t["title"] for t in column["tasks"]]


@pytest.fixture
async def ctx(client: AsyncClient, register_user: RegisterUser) -> Ctx:
    owner = await register_user("owner@example.com")
    member = await register_user("member@example.com")
    outsider = await register_user("outsider@example.com")
    r = await client.post("/api/projects", json={"name": "P"}, headers=owner.headers)
    project = r.json()
    await client.post(
        f"/api/projects/{project['id']}/members", json={"email": member.email}, headers=owner.headers
    )
    columns = {c["status"]: c["id"] for c in project["board"]["columns"]}
    return Ctx(client, project["id"], columns, owner, member, outsider)


async def test_board_has_four_empty_columns(ctx: Ctx) -> None:
    board = await ctx.board()
    assert [(c["name"], c["tasks"]) for c in board["columns"]] == [
        ("To Do", []), ("In Progress", []), ("Review", []), ("Done", []),
    ]


async def test_new_tasks_go_to_end_of_todo(ctx: Ctx) -> None:
    for title in ("A", "B", "C"):
        task = await ctx.create_task(title=title)
        assert task["status"] == "todo"
        assert task["column_id"] == ctx.columns["todo"]

    board = await ctx.board()
    todo = board["columns"][0]["tasks"]
    assert [(t["title"], t["position"]) for t in todo] == [("A", 0), ("B", 1), ("C", 2)]
    assert todo[0]["allowed_statuses"] == ["in_progress"]


async def test_factory_rules_via_api(ctx: Ctx) -> None:
    bug = await ctx.create_task(title="Lỗi", task_type="bug", description="Các bước...")
    assert bug["priority"] == "high"

    r = await ctx.client.post(
        f"/api/projects/{ctx.project_id}/tasks",
        json={"title": "Lỗi", "task_type": "bug"},
        headers=ctx.owner.headers,
    )
    assert r.status_code == 400


async def test_reorder_within_column(ctx: Ctx) -> None:
    a, _, c = [await ctx.create_task(title=t) for t in ("A", "B", "C")]

    r = await ctx.move(c["id"], "todo", position=0)
    assert r.status_code == 200
    assert r.json()["from_position"] == 2 and r.json()["to_position"] == 0
    assert await ctx.column_titles("todo") == ["C", "A", "B"]

    await ctx.move(a["id"], "todo", position=99)  # vị trí quá lớn -> cuối cột
    assert await ctx.column_titles("todo") == ["C", "B", "A"]


async def test_valid_move_changes_status_and_renumbers_both_columns(ctx: Ctx) -> None:
    a, b, _ = [await ctx.create_task(title=t) for t in ("A", "B", "C")]

    r = await ctx.move(a["id"], "in_progress")
    assert r.status_code == 200
    body = r.json()
    assert (body["from_status"], body["to_status"]) == ("todo", "in_progress")
    assert body["from_column_id"] == ctx.columns["todo"]

    board = await ctx.board()
    todo = board["columns"][0]["tasks"]
    assert [(t["title"], t["position"]) for t in todo] == [("B", 0), ("C", 1)]
    assert [t["title"] for t in board["columns"][1]["tasks"]] == ["A"]


async def test_invalid_move_is_rejected_by_state(ctx: Ctx) -> None:
    task = await ctx.create_task(title="A")

    r = await ctx.move(task["id"], "done")
    assert r.status_code == 409
    error = r.json()["error"]
    assert error["code"] == "invalid_transition"
    assert error["details"]["allowed"] == ["in_progress"]
    # Task giữ nguyên chỗ cũ
    assert await ctx.column_titles("todo") == ["A"]


async def test_full_lifecycle_sets_completed_at(ctx: Ctx) -> None:
    task = await ctx.create_task(title="A")
    for status in ("in_progress", "review", "done"):
        assert (await ctx.move(task["id"], status)).status_code == 200

    detail = (await ctx.client.get(f"/api/tasks/{task['id']}", headers=ctx.owner.headers)).json()
    assert detail["status"] == "done"
    assert detail["completed_at"] is not None
    assert detail["progress"] == 100

    # Mở lại: Done -> In Progress
    assert (await ctx.move(task["id"], "in_progress")).status_code == 200
    detail = (await ctx.client.get(f"/api/tasks/{task['id']}", headers=ctx.owner.headers)).json()
    assert detail["completed_at"] is None


async def test_change_status_endpoint_uses_same_state_rules(ctx: Ctx) -> None:
    task = await ctx.create_task(title="A")
    url = f"/api/tasks/{task['id']}/status"

    r = await ctx.client.post(url, json={"status": "review"}, headers=ctx.owner.headers)
    assert r.status_code == 409

    r = await ctx.client.post(url, json={"status": "in_progress"}, headers=ctx.owner.headers)
    assert r.status_code == 200
    assert r.json()["to_column_id"] == ctx.columns["in_progress"]


async def test_parent_progress_and_done_guard(ctx: Ctx) -> None:
    story = await ctx.create_task(title="Story", task_type="story")
    c1 = await ctx.create_task(title="F1", parent_id=story["id"])
    c2 = await ctx.create_task(title="F2", parent_id=story["id"])

    async def parent_detail() -> dict[str, Any]:
        return (await ctx.client.get(f"/api/tasks/{story['id']}", headers=ctx.owner.headers)).json()

    detail = await parent_detail()
    assert detail["progress"] == 0
    assert [s["title"] for s in detail["subtasks"]] == ["F1", "F2"]

    for status in ("in_progress", "review", "done"):
        await ctx.move(c1["id"], status)
    assert (await parent_detail())["progress"] == 50

    # Cha chưa thể Done khi F2 chưa xong
    await ctx.move(story["id"], "in_progress")
    await ctx.move(story["id"], "review")
    r = await ctx.move(story["id"], "done")
    assert r.status_code == 409
    assert r.json()["error"]["details"]["unfinished_subtasks"] == 1

    for status in ("in_progress", "review", "done"):
        await ctx.move(c2["id"], status)
    assert (await parent_detail())["progress"] == 100
    assert (await ctx.move(story["id"], "done")).status_code == 200

    # Thẻ trên board cũng có tiến độ & số task con
    board = await ctx.board()
    card = next(t for col in board["columns"] for t in col["tasks"] if t["id"] == story["id"])
    assert (card["subtask_count"], card["completed_subtask_count"], card["progress"]) == (2, 2, 100)

    # Không thể thêm con vào task cha đã Done
    r = await ctx.client.post(
        f"/api/projects/{ctx.project_id}/tasks",
        json={"title": "F3", "parent_id": story["id"]},
        headers=ctx.owner.headers,
    )
    assert r.status_code == 400


async def test_cannot_move_to_column_of_other_project(ctx: Ctx, register_user: RegisterUser) -> None:
    task = await ctx.create_task(title="A")
    other = (await ctx.client.post("/api/projects", json={"name": "Khác"}, headers=ctx.owner.headers)).json()
    foreign_column = other["board"]["columns"][1]["id"]

    r = await ctx.client.post(
        f"/api/tasks/{task['id']}/move",
        json={"column_id": foreign_column, "position": 0},
        headers=ctx.owner.headers,
    )
    assert r.status_code == 404


async def test_permissions_on_tasks(ctx: Ctx) -> None:
    parent = await ctx.create_task(user=ctx.member, title="Của member")
    await ctx.create_task(title="Con", parent_id=parent["id"])

    # Member: tạo, sửa, di chuyển được
    assert (await ctx.move(parent["id"], "in_progress", user=ctx.member)).status_code == 200
    r = await ctx.client.patch(
        f"/api/tasks/{parent['id']}", json={"priority": "urgent"}, headers=ctx.member.headers
    )
    assert r.status_code == 200 and r.json()["priority"] == "urgent"
    # ...nhưng không xóa được
    assert (await ctx.client.delete(f"/api/tasks/{parent['id']}", headers=ctx.member.headers)).status_code == 403

    # Người ngoài không xem được board/task
    r = await ctx.client.get(f"/api/projects/{ctx.project_id}/board", headers=ctx.outsider.headers)
    assert r.status_code == 403
    assert (await ctx.client.get(f"/api/tasks/{parent['id']}", headers=ctx.outsider.headers)).status_code == 403
    assert (await ctx.move(parent["id"], "todo", user=ctx.outsider)).status_code == 403

    # Owner xóa task cha -> task con bị xóa theo
    assert (await ctx.client.delete(f"/api/tasks/{parent['id']}", headers=ctx.owner.headers)).status_code == 204
    board = await ctx.board()
    assert all(col["tasks"] == [] for col in board["columns"])

    assert (await ctx.client.get("/api/tasks/99999", headers=ctx.owner.headers)).status_code == 404


async def test_assignee_must_be_member(ctx: Ctx) -> None:
    r = await ctx.client.post(
        f"/api/projects/{ctx.project_id}/tasks",
        json={"title": "X", "assignee_id": ctx.outsider.id},
        headers=ctx.owner.headers,
    )
    assert r.status_code == 400

    task = await ctx.create_task(title="X", assignee_id=ctx.member.id, deadline="2030-01-01T10:00:00")
    assert task["assignee"]["id"] == ctx.member.id

    r = await ctx.client.patch(
        f"/api/tasks/{task['id']}", json={"assignee_id": ctx.owner.id, "title": "Y"}, headers=ctx.owner.headers
    )
    assert r.status_code == 200
    assert (r.json()["assignee"]["id"], r.json()["title"]) == (ctx.owner.id, "Y")

    r = await ctx.client.patch(f"/api/tasks/{task['id']}", json={"title": None}, headers=ctx.owner.headers)
    assert r.status_code == 422
