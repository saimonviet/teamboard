"""Tạo tài khoản demo + một dự án mẫu có sẵn task, task con, bình luận, deadline trễ hạn.

Gọi qua API của backend đang chạy (mặc định http://127.0.0.1:8000), nên dữ liệu đi qua đầy đủ
Factory / State / Proxy và sinh thông báo + nhật ký như thao tác thật.
Chạy lại nhiều lần không tạo trùng (tài khoản đã có thì chỉ đăng nhập, dự án đã có thì bỏ qua).

    python scripts/seed_demo.py [--base-url http://127.0.0.1:8000]
"""

import argparse
import sys
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

PASSWORD = "demo1234"
ACCOUNTS = [
    ("an@example.com", "Nguyễn An", "owner"),
    ("binh@example.com", "Trần Bình", "manager"),
    ("chi@example.com", "Lê Chi", "member"),
]
PROJECT_NAME = "Đồ án Kanban (Demo)"
REMINDER_TASK = "Chuẩn bị slide bảo vệ"
WORKFLOW = ["in_progress", "review", "done"]


class Api:
    def __init__(self, base_url: str) -> None:
        self.http = httpx.Client(base_url=f"{base_url.rstrip('/')}/api", timeout=15)

    def call(self, method: str, path: str, token: str | None = None, **kwargs: Any) -> Any:
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        response = self.http.request(method, path, headers=headers, **kwargs)
        if response.status_code >= 400:
            raise RuntimeError(f"{method} {path} -> {response.status_code}: {response.text}")
        return response.json() if response.content else None

    def account(self, email: str, name: str) -> tuple[int, str]:
        """Đăng ký nếu chưa có, trả về (user_id, token)."""
        response = self.http.post("/auth/register", json={"email": email, "password": PASSWORD, "full_name": name})
        if response.status_code not in (201, 409):
            raise RuntimeError(f"Đăng ký {email} thất bại: {response.text}")
        token = self.call("POST", "/auth/login", json={"email": email, "password": PASSWORD})["access_token"]
        return self.call("GET", "/auth/me", token)["id"], token


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    args = parser.parse_args()
    api = Api(args.base_url)

    try:
        api.call("GET", "/health")
    except Exception as exc:  # backend chưa chạy
        print(f"Không gọi được backend ở {args.base_url}: {exc}")
        return 1

    users = {role: (email, *api.account(email, name)) for email, name, role in ACCOUNTS}
    _, owner_id, owner = users["owner"]
    _, manager_id, manager = users["manager"]
    _, member_id, member = users["member"]

    if any(p["name"] == PROJECT_NAME for p in api.call("GET", "/projects", owner)):
        print(f'Dự án "{PROJECT_NAME}" đã có — bỏ qua phần tạo dữ liệu.')
    else:
        project = api.call("POST", "/projects", owner, json={
            "name": PROJECT_NAME,
            "description": "Dự án mẫu để thử kéo thả, hoàn tác, thông báo và thống kê",
        })
        pid = project["id"]
        api.call("POST", f"/projects/{pid}/members", owner, json={"email": users["manager"][0], "role": "manager"})
        api.call("POST", f"/projects/{pid}/members", owner, json={"email": users["member"][0], "role": "member"})

        now = datetime.now(timezone.utc)

        def task(token: str, **payload: Any) -> int:
            return api.call("POST", f"/projects/{pid}/tasks", token, json=payload)["id"]

        def advance(token: str, task_id: int, target: str) -> None:
            """Đi từng bước theo vòng đời (State không cho nhảy cóc)."""
            for status in WORKFLOW[: WORKFLOW.index(target) + 1]:
                api.call("POST", f"/tasks/{task_id}/status", token, json={"status": status})

        def due(days: float) -> str:
            return (now + timedelta(days=days)).isoformat()

        story = task(owner, title="Đăng nhập và phân quyền", task_type="story",
                     description="Là thành viên nhóm, tôi muốn đăng nhập để chỉ thấy dự án của mình.")
        login_api = task(owner, title="API đăng nhập JWT", parent_id=story, assignee_id=manager_id, deadline=due(3))
        register_ui = task(owner, title="Giao diện đăng ký", parent_id=story, assignee_id=member_id, deadline=due(5))
        task(owner, title="Kiểm tra quyền theo vai trò", parent_id=story, assignee_id=manager_id)

        board_story = task(owner, title="Bảng Kanban kéo thả", task_type="story")
        drag = task(manager, title="Kéo thả bằng dnd-kit", parent_id=board_story, assignee_id=member_id,
                    priority="high", deadline=due(-2))  # đã trễ hạn
        undo = task(manager, title="Hoàn tác / làm lại", parent_id=board_story, assignee_id=manager_id)

        bug = task(member, title="Lỗi đếm sai số thông báo chưa đọc", task_type="bug",
                   description="1. Mở 2 tab\n2. Đánh dấu đã đọc ở tab 1\n3. Tab 2 vẫn hiện số cũ",
                   assignee_id=member_id, deadline=due(-1))  # đã trễ hạn
        task(owner, title="Viết tài liệu sơ đồ lớp", assignee_id=owner_id, priority="low", deadline=due(7))
        stats = task(owner, title="Trang thống kê Recharts", assignee_id=member_id, deadline=due(4))

        advance(manager, login_api, "done")
        advance(member, register_ui, "review")
        advance(manager, undo, "done")
        advance(member, drag, "in_progress")
        advance(member, bug, "in_progress")
        advance(owner, stats, "in_progress")

        api.call("POST", f"/tasks/{drag}/comments", owner, json={"content": "Nhớ chặn kéo sang cột không hợp lệ nhé."})
        api.call("POST", f"/tasks/{drag}/comments", member, json={"content": "Đã dùng allowed_statuses để làm mờ cột."})
        api.call("POST", f"/tasks/{bug}/comments", manager, json={"content": "Có thể do chưa đồng bộ lại sau khi đọc."})
        print(f'Đã tạo dự án "{PROJECT_NAME}" với 10 task, task con, bình luận và 2 task trễ hạn.')

    # Task sắp đến hạn để thấy tính năng nhắc việc (tạo riêng, kể cả khi dự án đã có từ trước)
    project = next(p for p in api.call("GET", "/projects", owner) if p["name"] == PROJECT_NAME)
    board = api.call("GET", f"/projects/{project['id']}/board", owner)
    titles = {t["title"] for column in board["columns"] for t in column["tasks"]}
    if REMINDER_TASK not in titles:
        deadline = (datetime.now(timezone.utc) + timedelta(hours=6)).isoformat()
        api.call("POST", f"/projects/{project['id']}/tasks", owner, json={
            "title": REMINDER_TASK, "assignee_id": member_id, "deadline": deadline, "priority": "high",
        })
        print(f'Đã tạo task "{REMINDER_TASK}" hạn sau 6 giờ, giao cho {users["member"][0]} '
              "(nhắc việc sẽ gửi ở lượt quét kế tiếp).")

    print("\nTài khoản demo (mật khẩu chung: %s)" % PASSWORD)
    for email, name, role in ACCOUNTS:
        print(f"  {role:<8} {email:<20} {name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
