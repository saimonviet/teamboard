"""Kiểm thử E2E giao diện: trình duyệt thật -> Vite (5173, proxy) -> FastAPI (8000).

Chạy (backend + frontend đang chạy):
    pip install -r e2e/requirements.txt && python -m playwright install chromium
    python e2e/ui_flow.py e2e/screenshots
Kịch bản dùng 2 người dùng (2 trình duyệt) để kiểm tra cả thông báo realtime qua WebSocket.
"""

import random
import re
import sys
from pathlib import Path

from playwright.sync_api import Locator, Page, expect, sync_playwright

BASE = "http://127.0.0.1:5173"
SHOTS = Path(sys.argv[1] if len(sys.argv) > 1 else "e2e/screenshots")
SHOTS.mkdir(parents=True, exist_ok=True)
n = random.randint(0, 10**6)
OWNER_EMAIL, MEMBER_EMAIL = f"owner{n}@example.com", f"member{n}@example.com"
problems: list[str] = []


def watch(page: Page, name: str) -> None:
    """Gom lỗi console / lỗi JS chưa bắt — cuối kịch bản phải bằng 0."""
    page.on("console", lambda m: problems.append(f"[{name}] console.{m.type}: {m.text}") if m.type == "error" else None)
    page.on("pageerror", lambda e: problems.append(f"[{name}] pageerror: {e}"))


def column(page: Page, name: str) -> Locator:
    return page.locator(f'section[aria-label="{name}"]')


def drag(page: Page, source: Locator, target: Locator, shot: str | None = None) -> None:
    expect(page.get_by_text("Đang lưu...")).to_have_count(0)  # chờ lần lưu trước xong
    page.wait_for_timeout(300)
    sb, tb = source.bounding_box(), target.bounding_box()
    assert sb and tb
    sx, sy = sb["x"] + sb["width"] / 2, sb["y"] + sb["height"] / 2
    page.mouse.move(sx, sy)
    page.mouse.down()
    page.mouse.move(sx + 12, sy + 12, steps=5)  # vượt ngưỡng 6px của PointerSensor
    page.mouse.move(tb["x"] + tb["width"] / 2, tb["y"] + 60, steps=25)
    if shot:
        page.screenshot(path=str(SHOTS / shot))
    page.mouse.up()


def step(message: str) -> None:
    print("✓", message, flush=True)


with sync_playwright() as p:
    browser = p.chromium.launch()
    owner = browser.new_context(viewport={"width": 1440, "height": 900}).new_page()
    watch(owner, "owner")

    # ---------- Đăng ký / đăng nhập ----------
    owner.goto(BASE + "/")
    expect(owner).to_have_url(re.compile("/login"))
    owner.screenshot(path=str(SHOTS / "0_login.png"))
    owner.get_by_role("tab", name="Đăng ký").click()
    owner.get_by_label("Họ tên").fill("Nguyễn An")
    owner.get_by_label("Email").fill(OWNER_EMAIL)
    owner.get_by_label("Mật khẩu").fill("secret123")
    owner.get_by_role("button", name="Tạo tài khoản").click()
    expect(owner.get_by_role("heading", name="Dự án của tôi")).to_be_visible()
    step("Đăng ký + tự đăng nhập, chuyển về danh sách dự án")

    # ---------- Tạo dự án ----------
    owner.screenshot(path=str(SHOTS / "0_projects_empty.png"))
    owner.get_by_role("button", name="Dự án mới", exact=True).click()
    owner.get_by_label("Tên dự án").fill("Đồ án Kanban")
    owner.get_by_role("dialog").get_by_role("button", name="Tạo dự án", exact=True).click()
    expect(owner.get_by_role("heading", name="Đồ án Kanban")).to_be_visible()
    for name in ("To Do", "In Progress", "Review", "Done"):
        expect(column(owner, name)).to_be_visible()
    project_url = owner.url
    step("Tạo dự án -> board có 4 cột mặc định (Facade)")

    # ---------- Tạo task (Factory) ----------
    def create_task(title: str, task_type: str, description: str | None = None) -> None:
        owner.get_by_role("button", name="Tạo task", exact=True).click()
        dialog = owner.get_by_role("dialog")
        dialog.get_by_label("Tiêu đề").fill(title)
        dialog.locator("label").filter(has_text={"story": "Story", "feature": "Feature", "bug": "Bug"}[task_type]).click()
        if description:
            dialog.get_by_label(re.compile("^Mô tả")).fill(description)
        dialog.get_by_role("button", name="Tạo task").click()
        expect(owner.get_by_role("dialog")).to_have_count(0)
        expect(column(owner, "To Do").get_by_text(title)).to_be_visible()

    create_task("Thiết kế CSDL", "story")
    create_task("API đăng nhập", "feature")
    create_task("Lỗi logout", "bug", "1. Đăng nhập 2. Bấm đăng xuất 3. Lỗi 500")
    step("Tạo 3 task Story/Feature/Bug qua form")

    # ---------- Kéo thả hợp lệ ----------
    drag(owner, column(owner, "To Do").get_by_text("API đăng nhập"), column(owner, "In Progress"))
    expect(column(owner, "In Progress").get_by_text("API đăng nhập")).to_be_visible()
    expect(column(owner, "To Do").get_by_text("API đăng nhập")).to_have_count(0)
    step("Kéo To Do -> In Progress thành công")

    # ---------- Kéo thả bị State chặn ----------
    drag(owner, column(owner, "To Do").get_by_text("Lỗi logout"), column(owner, "Done"), shot="0_dragging_blocked.png")
    expect(owner.get_by_text("Không thể chuyển từ To Do sang Done")).to_be_visible()
    expect(column(owner, "To Do").get_by_text("Lỗi logout")).to_be_visible()
    step("Kéo To Do -> Done bị chặn, task giữ nguyên chỗ")

    # ---------- Undo / Redo (Command) ----------
    owner.wait_for_timeout(400)  # nhịp thao tác của người thật sau khi thả chuột
    owner.get_by_role("button", name="Hoàn tác", exact=True).click()
    expect(column(owner, "To Do").get_by_text("API đăng nhập")).to_be_visible()
    owner.get_by_role("button", name="Làm lại", exact=True).click()
    expect(column(owner, "In Progress").get_by_text("API đăng nhập")).to_be_visible()
    owner.keyboard.press("Control+z")
    expect(column(owner, "To Do").get_by_text("API đăng nhập")).to_be_visible()
    owner.keyboard.press("Control+y")
    expect(column(owner, "In Progress").get_by_text("API đăng nhập")).to_be_visible()
    step("Hoàn tác / làm lại bằng nút và Ctrl+Z / Ctrl+Y")
    owner.screenshot(path=str(SHOTS / "1_board.png"), full_page=True)

    # ---------- Chi tiết task: task con (Composite) + bình luận ----------
    column(owner, "To Do").get_by_text("Thiết kế CSDL").click()
    dialog = owner.get_by_role("dialog")
    expect(dialog.get_by_label("Tiêu đề")).to_have_value("Thiết kế CSDL")
    dialog.get_by_placeholder("Tiêu đề task con").fill("Bảng users")
    dialog.get_by_role("button", name="Thêm", exact=True).click()
    expect(dialog.get_by_role("button", name=re.compile("Bảng users"))).to_be_visible()
    dialog.get_by_placeholder("Viết bình luận...").fill("Bắt đầu thiết kế nhé")
    dialog.get_by_role("button", name="Gửi").click()
    # Bình luận phải nằm trong danh sách (không phải chỉ còn trong ô nhập) và ô nhập được xóa
    expect(dialog.locator("li").filter(has_text="Bắt đầu thiết kế nhé")).to_be_visible()
    expect(dialog.get_by_placeholder("Viết bình luận...")).to_have_value("")
    expect(dialog.get_by_text("Chưa có bình luận.")).to_have_count(0)
    # Chỉ hiện bước hợp lệ theo State: To Do chỉ có "Chuyển sang In Progress"
    expect(dialog.get_by_role("button", name=re.compile("^Chuyển sang"))).to_have_count(1)
    owner.screenshot(path=str(SHOTS / "2_task_detail.png"), full_page=True)
    owner.keyboard.press("Escape")
    expect(owner.get_by_role("dialog")).to_have_count(0)
    expect(column(owner, "To Do").get_by_label("Task con 0/1")).to_be_visible()
    step("Popup chi tiết: thêm task con, bình luận, nút trạng thái theo State; thẻ cha hiện 0/1")

    # ---------- Thành viên ----------
    owner.request.post(
        BASE + "/api/auth/register",
        data={"email": MEMBER_EMAIL, "password": "secret123", "full_name": "Trần Bình"},
    )
    owner.get_by_role("link", name="Thành viên", exact=True).click()
    owner.get_by_label("Email người dùng đã đăng ký").fill(MEMBER_EMAIL)
    owner.get_by_role("button", name="Thêm vào dự án").click()
    expect(owner.get_by_role("cell", name=re.compile("Trần Bình.*@"))).to_be_visible()
    step("Mời thành viên qua trang Thành viên")

    # ---------- Thông báo realtime (Observer + WebSocket) ----------
    member = browser.new_context(viewport={"width": 1280, "height": 800}).new_page()
    watch(member, "member")
    member.goto(BASE + "/login")
    member.get_by_label("Email").fill(MEMBER_EMAIL)
    member.get_by_label("Mật khẩu").fill("secret123")
    member.get_by_role("button", name="Đăng nhập", exact=True).click()
    expect(member.get_by_role("heading", name="Dự án của tôi")).to_be_visible()
    expect(member.get_by_title("Đang nhận realtime")).to_be_attached(timeout=10_000)
    expect(member.get_by_role("button", name="Thông báo, 1 chưa đọc")).to_be_visible()  # member_added
    step("Member đăng nhập, WebSocket đã kết nối, có 1 thông báo được thêm vào dự án")

    owner.goto(project_url)
    column(owner, "In Progress").get_by_text("API đăng nhập").click()
    dialog = owner.get_by_role("dialog")
    dialog.get_by_label("Người phụ trách").select_option(label="Trần Bình")
    dialog.get_by_role("button", name="Lưu thay đổi").click()
    expect(owner.get_by_text("Đã lưu thay đổi")).to_be_visible()
    owner.keyboard.press("Escape")

    expect(member.get_by_text('Nguyễn An đã giao cho bạn task "API đăng nhập"')).to_be_visible()
    expect(member.get_by_role("button", name="Thông báo, 2 chưa đọc")).to_be_visible()
    step("Member nhận toast realtime + chuông tăng lên 2")

    member.get_by_role("button", name="Thông báo, 2 chưa đọc").click()
    member.wait_for_timeout(400)  # chờ hiệu ứng mở dropdown
    member.screenshot(path=str(SHOTS / "3_notifications.png"))
    member.get_by_role("button", name=re.compile("Bạn được giao việc")).click()
    expect(member.get_by_role("dialog").get_by_label("Tiêu đề")).to_have_value("API đăng nhập")
    expect(member.get_by_role("button", name="Thông báo, 1 chưa đọc")).to_be_visible()
    step("Bấm thông báo -> mở đúng task trên board, đánh dấu đã đọc")
    member.keyboard.press("Escape")

    # Member kéo task -> board của owner tự cập nhật nhờ thông báo realtime
    owner.goto(project_url)
    drag(member, column(member, "In Progress").get_by_text("API đăng nhập"), column(member, "Review"))
    expect(column(member, "Review").get_by_text("API đăng nhập")).to_be_visible()
    expect(column(owner, "Review").get_by_text("API đăng nhập")).to_be_visible(timeout=10_000)
    step("Member kéo task sang Review -> board của owner tự tải lại")

    # Member không có quyền xóa task -> không hiện nút
    column(member, "Review").get_by_text("API đăng nhập").click()
    expect(member.get_by_role("dialog").get_by_role("button", name="Xóa task")).to_have_count(0)
    member.keyboard.press("Escape")
    step("Member không thấy nút Xóa task (phân quyền)")

    # ---------- Giao diện điện thoại ----------
    member.set_viewport_size({"width": 390, "height": 844})
    member.goto(project_url)
    expect(column(member, "To Do")).to_be_visible()
    member.screenshot(path=str(SHOTS / "6_mobile_board.png"))
    member.get_by_role("button", name="Mở menu").click()
    expect(member.get_by_role("button", name="Đóng menu")).to_be_visible()
    member.screenshot(path=str(SHOTS / "7_mobile_menu.png"))
    member.get_by_role("button", name="Đóng menu").click()
    step("Giao diện điện thoại: board hiển thị, menu ngăn kéo mở / đóng được")

    # ---------- Nhật ký ----------
    owner.get_by_role("link", name="Nhật ký").click()
    log = owner.locator("main ol")  # tránh trùng với toast realtime cùng nội dung
    expect(log.get_by_text('đã tạo dự án "Đồ án Kanban"')).to_be_visible()
    expect(log.get_by_text('đã chuyển "API đăng nhập" từ In Progress sang Review')).to_be_visible()
    expect(log.get_by_text("đã giao task \"API đăng nhập\" cho Trần Bình")).to_be_visible()
    owner.screenshot(path=str(SHOTS / "4_activity.png"), full_page=True)
    step("Trang nhật ký hiển thị đúng câu mô tả")

    # ---------- Thống kê ----------
    owner.get_by_role("link", name="Thống kê").click()
    for title in ("Task theo trạng thái", "Tỉ lệ hoàn thành", "Tiến độ theo thời gian", "Task theo thành viên", "Task trễ hạn"):
        expect(owner.get_by_role("heading", name=title)).to_be_visible()
    expect(owner.locator(".recharts-surface").first).to_be_visible()
    expect(owner.get_by_text("Tổng số task")).to_be_visible()
    owner.wait_for_timeout(500)
    owner.screenshot(path=str(SHOTS / "5_statistics.png"), full_page=True)
    owner.get_by_role("button", name="Xem dạng bảng").first.click()
    expect(owner.get_by_role("columnheader", name="Số task")).to_be_visible()
    owner.get_by_role("button", name="30 ngày").click()
    expect(owner.get_by_role("button", name="30 ngày")).to_have_attribute("aria-pressed", "true")
    step("Trang thống kê: 5 biểu đồ, bảng dữ liệu, đổi khoảng thời gian")

    # ---------- Đăng xuất ----------
    owner.get_by_role("button", name="Đăng xuất").click()
    expect(owner).to_have_url(re.compile("/login"))
    step("Đăng xuất")

    browser.close()

print("\nCONSOLE/PAGE ERRORS:", len(problems))
for line in problems:
    print("  ", line)
