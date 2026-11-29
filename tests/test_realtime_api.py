"""End-to-end: Service phát event -> Observer tạo thông báo & nhật ký; undo/redo qua API; bình luận."""

from dataclasses import dataclass
from typing import Any

import pytest
from fastapi import FastAPI
from httpx import AsyncClient

from app.model.events.domain_events import TaskCreated
from tests.conftest import AuthUser, RegisterUser


@dataclass
class Team:
    client: AsyncClient
    project_id: int
    columns: dict[str, int]
    owner: AuthUser
    member: AuthUser
    outsider: AuthUser

    async def create_task(self, user: AuthUser, **payload: Any) -> dict[str, Any]:
        r = await self.client.post(f"/api/projects/{self.project_id}/tasks", json=payload, headers=user.headers)
        assert r.status_code == 201, r.text
        return r.json()

    async def move(self, user: AuthUser, task_id: int, status: str, position: int = 0) -> Any:
        return await self.client.post(
            f"/api/tasks/{task_id}/move",
            json={"column_id": self.columns[status], "position": position},
            headers=user.headers,
        )

    async def notifications(self, user: AuthUser, **params: Any) -> dict[str, Any]:
        r = await self.client.get("/api/notifications", params=params, headers=user.headers)
        assert r.status_code == 200, r.text
        return r.json()

    async def undo(self, user: AuthUser) -> Any:
        return await self.client.post("/api/commands/undo", headers=user.headers)

    async def redo(self, user: AuthUser) -> Any:
        return await self.client.post("/api/commands/redo", headers=user.headers)

    async def task_location(self, task_id: int) -> tuple[str, int]:
        r = await self.client.get(f"/api/projects/{self.project_id}/board", headers=self.owner.headers)
        for column in r.json()["columns"]:
            for card in column["tasks"]:
                if card["id"] == task_id:
                    return column["status"], card["position"]
        raise AssertionError("task không có trên board")


@pytest.fixture
async def team(client: AsyncClient, register_user: RegisterUser) -> Team:
    owner = await register_user("owner@example.com", full_name="Chủ")
    member = await register_user("member@example.com", full_name="Mem")
    outsider = await register_user("outsider@example.com")
    project = (await client.post("/api/projects", json={"name": "Đồ án"}, headers=owner.headers)).json()
    r = await client.post(
        f"/api/projects/{project['id']}/members", json={"email": member.email}, headers=owner.headers
    )
    assert r.status_code == 201
    columns = {c["status"]: c["id"] for c in project["board"]["columns"]}
    return Team(client, project["id"], columns, owner, member, outsider)


# ---------------- Observer: thông báo ----------------
async def test_member_added_and_task_assigned_notifications(team: Team) -> None:
    await team.create_task(team.owner, title="Thiết kế DB", assignee_id=team.member.id)

    data = await team.notifications(team.member)
    assert data["unread_count"] == 2
    assert [n["type"] for n in data["items"]] == ["task_assigned", "member_added"]  # mới nhất trước
    assert data["items"][0]["message"] == 'Chủ đã giao cho bạn task "Thiết kế DB"'

    assert (await team.notifications(team.owner))["items"] == []  # người giao không tự nhận


async def test_reassign_via_update_notifies_new_assignee(team: Team) -> None:
    task = await team.create_task(team.member, title="X")
    await team.client.patch(f"/api/tasks/{task['id']}", json={"assignee_id": team.owner.id}, headers=team.member.headers)

    items = (await team.notifications(team.owner))["items"]
    assert [n["type"] for n in items] == ["task_assigned"]


async def test_status_change_notifies_creator(team: Team) -> None:
    task = await team.create_task(team.owner, title="API login", assignee_id=team.member.id)
    assert (await team.move(team.member, task["id"], "in_progress")).status_code == 200

    owner_items = (await team.notifications(team.owner))["items"]
    assert [n["type"] for n in owner_items] == ["status_changed"]
    assert owner_items[0]["message"] == 'Mem đã chuyển "API login" từ To Do sang In Progress'
    # member là actor -> không có status_changed
    assert "status_changed" not in [n["type"] for n in (await team.notifications(team.member))["items"]]


async def test_reorder_in_same_column_does_not_notify(team: Team) -> None:
    await team.create_task(team.owner, title="A", assignee_id=team.member.id)
    b = await team.create_task(team.owner, title="B", assignee_id=team.member.id)
    await team.move(team.owner, b["id"], "todo", position=0)
    types = [n["type"] for n in (await team.notifications(team.member))["items"]]
    assert "status_changed" not in types


async def test_comments_and_comment_notification(team: Team) -> None:
    task = await team.create_task(team.owner, title="Review code")
    r = await team.client.post(
        f"/api/tasks/{task['id']}/comments", json={"content": "  Đã xong phần 1  "}, headers=team.member.headers
    )
    assert r.status_code == 201
    assert r.json()["content"] == "Đã xong phần 1"
    assert r.json()["author"]["id"] == team.member.id

    comments = (await team.client.get(f"/api/tasks/{task['id']}/comments", headers=team.owner.headers)).json()
    assert [c["content"] for c in comments] == ["Đã xong phần 1"]

    [notification] = (await team.notifications(team.owner))["items"]
    assert notification["type"] == "comment_added"
    assert "Đã xong phần 1" in notification["message"]

    r = await team.client.post(
        f"/api/tasks/{task['id']}/comments", json={"content": "hi"}, headers=team.outsider.headers
    )
    assert r.status_code == 403


async def test_mark_read_and_read_all(team: Team) -> None:
    await team.create_task(team.owner, title="A", assignee_id=team.member.id)
    await team.create_task(team.owner, title="B", assignee_id=team.member.id)
    items = (await team.notifications(team.member))["items"]
    assert len(items) == 3

    r = await team.client.post(f"/api/notifications/{items[0]['id']}/read", headers=team.member.headers)
    assert r.status_code == 200 and r.json()["is_read"] is True
    assert (await team.notifications(team.member))["unread_count"] == 2
    assert len((await team.notifications(team.member, unread_only=True))["items"]) == 2

    # Không đọc được thông báo của người khác
    r = await team.client.post(f"/api/notifications/{items[1]['id']}/read", headers=team.owner.headers)
    assert r.status_code == 404

    r = await team.client.post("/api/notifications/read-all", headers=team.member.headers)
    assert r.json() == {"updated": 2}
    assert (await team.notifications(team.member))["unread_count"] == 0


# ---------------- Observer: nhật ký hoạt động ----------------
async def test_activity_log_records_who_did_what(team: Team) -> None:
    task = await team.create_task(team.owner, title="A", assignee_id=team.member.id)
    await team.move(team.member, task["id"], "in_progress")
    await team.client.post(f"/api/tasks/{task['id']}/comments", json={"content": "ok"}, headers=team.member.headers)
    await team.client.delete(f"/api/tasks/{task['id']}", headers=team.owner.headers)

    r = await team.client.get(f"/api/projects/{team.project_id}/activity", headers=team.member.headers)
    assert r.status_code == 200
    entries = [(e["action"], e["actor"]["id"] if e["actor"] else None) for e in reversed(r.json())]
    assert entries == [
        ("project.created", team.owner.id),
        ("member.added", team.owner.id),
        ("task.created", team.owner.id),
        ("task.assigned", team.owner.id),
        ("task.status_changed", team.member.id),
        ("comment.added", team.member.id),
        ("task.deleted", team.owner.id),
    ]
    status_entry = r.json()[2]
    assert status_entry["details"]["from_status"] == "todo"
    assert status_entry["details"]["to_status"] == "in_progress"

    r = await team.client.get(f"/api/projects/{team.project_id}/activity", headers=team.outsider.headers)
    assert r.status_code == 403


async def test_failing_handler_does_not_break_request(team: Team, app: FastAPI) -> None:
    async def broken_handler(_: TaskCreated) -> None:
        raise RuntimeError("handler hỏng")

    app.state.event_bus.subscribe(TaskCreated, broken_handler)
    task = await team.create_task(team.owner, title="Vẫn tạo được", assignee_id=team.member.id)
    assert task["title"] == "Vẫn tạo được"
    # Các handler khác vẫn chạy
    assert (await team.notifications(team.member))["items"][0]["type"] == "task_assigned"


# ---------------- Command: undo / redo ----------------
async def test_undo_redo_move_via_api(team: Team) -> None:
    a = await team.create_task(team.owner, title="A")
    b = await team.create_task(team.owner, title="B")
    assert await team.task_location(a["id"]) == ("todo", 0)

    await team.move(team.owner, a["id"], "in_progress")
    assert await team.task_location(a["id"]) == ("in_progress", 0)
    assert await team.task_location(b["id"]) == ("todo", 0)

    r = await team.undo(team.owner)
    assert r.status_code == 200
    body = r.json()
    assert body["action"] == "undo" and body["can_redo"] is True and body["can_undo"] is False
    assert await team.task_location(a["id"]) == ("todo", 0)
    assert await team.task_location(b["id"]) == ("todo", 1)

    r = await team.redo(team.owner)
    assert r.status_code == 200 and r.json()["action"] == "redo"
    assert await team.task_location(a["id"]) == ("in_progress", 0)

    history = (await team.client.get("/api/commands/history", headers=team.owner.headers)).json()
    assert history["can_undo"] is True and history["can_redo"] is False
    assert history["undo_stack"] == [f"Chuyển task #{a['id']} từ To Do sang In Progress"]


async def test_status_endpoint_is_undoable(team: Team) -> None:
    task = await team.create_task(team.owner, title="A")
    await team.client.post(f"/api/tasks/{task['id']}/status", json={"status": "in_progress"}, headers=team.owner.headers)
    assert (await team.undo(team.owner)).status_code == 200
    assert await team.task_location(task["id"]) == ("todo", 0)


async def test_undo_history_is_per_user(team: Team) -> None:
    task = await team.create_task(team.owner, title="A")
    await team.move(team.owner, task["id"], "in_progress")

    r = await team.undo(team.member)
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "nothing_to_undo"
    assert await team.task_location(task["id"]) == ("in_progress", 0)


async def test_undo_emits_events_and_respects_state(team: Team) -> None:
    task = await team.create_task(team.owner, title="A", assignee_id=team.member.id)
    for status in ("in_progress", "review", "done"):
        await team.move(team.owner, task["id"], status)
    await team.move(team.owner, task["id"], "in_progress")  # mở lại Done -> In Progress

    r = await team.undo(team.owner)  # hoàn tác = In Progress -> Done: State chặn
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "invalid_transition"
    history = (await team.client.get("/api/commands/history", headers=team.owner.headers)).json()
    assert len(history["undo_stack"]) == 4  # command bị từ chối vẫn còn

    # Hoàn tác lệnh không bị chặn vẫn tạo thông báo status_changed như thao tác thường
    other = await team.create_task(team.owner, title="B", assignee_id=team.member.id)
    await team.move(team.owner, other["id"], "in_progress")
    await team.undo(team.owner)
    latest = (await team.notifications(team.member))["items"][0]
    assert latest["type"] == "status_changed"
    assert "từ In Progress sang To Do" in latest["message"]


async def test_failed_move_not_recorded_and_undo_needs_permission(team: Team) -> None:
    task = await team.create_task(team.owner, title="A")
    assert (await team.move(team.owner, task["id"], "done")).status_code == 409
    assert (await team.undo(team.owner)).status_code == 409  # không có gì để hoàn tác

    await team.move(team.member, task["id"], "in_progress")
    # Member bị xóa khỏi dự án -> không còn quyền -> undo bị Proxy chặn
    await team.client.delete(f"/api/projects/{team.project_id}/members/{team.member.id}", headers=team.owner.headers)
    assert (await team.undo(team.member)).status_code == 403
    assert await team.task_location(task["id"]) == ("in_progress", 0)
