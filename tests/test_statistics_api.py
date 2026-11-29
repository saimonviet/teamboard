"""End-to-end: API thống kê (dữ liệu cho biểu đồ) và gợi ý / tự động phân công."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

import pytest
from fastapi import FastAPI
from httpx import AsyncClient

from app.controllers.dependencies import get_clock
from tests.conftest import AuthUser, RegisterUser


@dataclass
class Team:
    client: AsyncClient
    project_id: int
    owner: AuthUser
    member: AuthUser
    outsider: AuthUser

    async def task(self, **payload: Any) -> dict[str, Any]:
        payload.setdefault("title", "Task")
        r = await self.client.post(
            f"/api/projects/{self.project_id}/tasks", json=payload, headers=self.owner.headers
        )
        assert r.status_code == 201, r.text
        return r.json()

    async def get(self, url: str, user: AuthUser | None = None, **params: Any) -> Any:
        return await self.client.get(url, params=params, headers=(user or self.owner).headers)


@pytest.fixture
async def team(client: AsyncClient, register_user: RegisterUser) -> Team:
    owner = await register_user("owner@example.com", full_name="Owner")
    member = await register_user("member@example.com", full_name="Member")
    outsider = await register_user("outsider@example.com")
    project = (await client.post("/api/projects", json={"name": "P"}, headers=owner.headers)).json()
    await client.post(f"/api/projects/{project['id']}/members", json={"email": member.email}, headers=owner.headers)
    return Team(client, project["id"], owner, member, outsider)


async def test_strategy_catalogs(team: Team) -> None:
    stats = (await team.get("/api/statistics/strategies")).json()
    assert [s["key"] for s in stats] == ["by_status", "by_member", "completion", "overdue", "timeline"]
    assignment = (await team.get("/api/assignment/strategies")).json()
    assert [s["key"] for s in assignment] == ["least_busy", "round_robin"]


async def test_dashboard_returns_chart_ready_data(team: Team) -> None:
    a = await team.task(title="A", assignee_id=team.member.id)
    await team.task(title="B")
    await team.client.post(f"/api/tasks/{a['id']}/status", json={"status": "in_progress"}, headers=team.owner.headers)

    r = await team.get(f"/api/projects/{team.project_id}/statistics", days=7)
    assert r.status_code == 200
    charts = {c["key"]: c for c in r.json()["charts"]}
    assert list(charts) == ["by_status", "by_member", "completion", "overdue", "timeline"]

    status_counts = {row["status"]: row["count"] for row in charts["by_status"]["data"]}
    assert status_counts == {"todo": 1, "in_progress": 1, "review": 0, "done": 0}

    member_rows = {row["name"]: row for row in charts["by_member"]["data"]}
    assert member_rows["Member"]["in_progress"] == 1
    assert member_rows["Chưa giao"]["todo"] == 1
    assert member_rows["Owner"]["total"] == 0

    timeline = charts["timeline"]
    assert len(timeline["data"]) == 7
    assert timeline["data"][-1]["total_created"] == 2
    # Mỗi biểu đồ có x_key và series trỏ tới các trường có trong data
    for chart in charts.values():
        for row in chart["data"]:
            assert chart["x_key"] in row
            assert all(series["key"] in row for series in chart["series"])


async def test_overdue_uses_injected_clock(team: Team, app: FastAPI) -> None:
    deadline = datetime(2030, 1, 1, 0, 0, tzinfo=timezone.utc)
    await team.task(title="Hạn 2030", deadline=deadline.isoformat())

    r = await team.get(f"/api/projects/{team.project_id}/statistics/overdue")
    assert r.json()["data"] == []  # hôm nay chưa trễ

    app.dependency_overrides[get_clock] = lambda: (lambda: deadline + timedelta(days=3, hours=5))
    r = await team.get(f"/api/projects/{team.project_id}/statistics/overdue")
    [row] = r.json()["data"]
    assert (row["title"], row["days_overdue"], row["hours_overdue"]) == ("Hạn 2030", 3, 77)


async def test_statistics_errors_and_permissions(team: Team) -> None:
    base = f"/api/projects/{team.project_id}/statistics"
    assert (await team.get(f"{base}/by_status", team.member)).status_code == 200
    assert (await team.get(f"{base}/by_status", team.outsider)).status_code == 403
    assert (await team.get(base, team.outsider)).status_code == 403
    assert (await team.get("/api/projects/9999/statistics")).status_code == 404

    r = await team.get(f"{base}/unknown")
    assert r.status_code == 400
    assert "timeline" in r.json()["error"]["details"]["available"]
    assert (await team.get(base, days=0)).status_code == 422
    assert (await team.get(base, days=366)).status_code == 422


async def test_assignment_suggestions(team: Team) -> None:
    await team.task(title="X", assignee_id=team.owner.id)
    url = f"/api/projects/{team.project_id}/assignment-suggestion"

    least = (await team.get(url, team.member, strategy="least_busy")).json()
    assert least["suggested"]["id"] == team.member.id
    assert [(c["user"]["id"], c["open_tasks"]) for c in least["ranking"]] == [(team.member.id, 0), (team.owner.id, 1)]

    rr = (await team.get(url, strategy="round_robin")).json()
    assert rr["suggested"]["id"] == team.member.id  # người kế tiếp sau owner
    assert rr["reason"] == "Đến lượt Member theo vòng xoay"

    assert (await team.get(url, strategy="random")).status_code == 400
    assert (await team.get(url, team.outsider)).status_code == 403


async def test_auto_assign_round_robin_rotates_and_notifies(team: Team) -> None:
    tasks = [await team.task(title=f"T{i}") for i in range(3)]
    assigned = []
    for task in tasks:
        r = await team.client.post(
            f"/api/tasks/{task['id']}/auto-assign", json={"strategy": "round_robin"}, headers=team.member.headers
        )
        assert r.status_code == 200, r.text
        assert r.json()["task"]["assignee"]["id"] == r.json()["suggestion"]["suggested"]["id"]
        assigned.append(r.json()["task"]["assignee"]["id"])

    # Chưa có task nào được giao -> bắt đầu từ người vào dự án trước (owner), rồi xoay vòng.
    # Mốc xoay lấy từ task có người giao tạo gần nhất trong DB (không giữ trạng thái trong bộ nhớ).
    assert assigned == [team.owner.id, team.member.id, team.owner.id]

    # Giao qua TaskService -> Observer tạo thông báo cho người được giao (trừ chính người bấm)
    owner_notifications = (await team.get("/api/notifications")).json()["items"]
    assert "task_assigned" in [n["type"] for n in owner_notifications]


async def test_auto_assign_least_busy_and_permissions(team: Team) -> None:
    await team.task(title="Đang làm", assignee_id=team.owner.id)
    task = await team.task(title="Mới")

    r = await team.client.post(f"/api/tasks/{task['id']}/auto-assign", json={}, headers=team.owner.headers)
    assert r.status_code == 200
    assert r.json()["suggestion"]["strategy"] == "least_busy"
    assert r.json()["task"]["assignee"]["id"] == team.member.id

    r = await team.client.post(f"/api/tasks/{task['id']}/auto-assign", json={}, headers=team.outsider.headers)
    assert r.status_code == 403
    r = await team.client.post("/api/tasks/9999/auto-assign", json={}, headers=team.owner.headers)
    assert r.status_code == 404
