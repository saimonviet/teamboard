"""VIEW (MVC) — biểu diễn dữ liệu mà API nhận vào / trả ra.

Backend là API JSON nên "View" ở đây là các schema Pydantic (định dạng request/response) và
presenter (`task_presenter.py`) dựng view model từ entity. Giao diện người dùng hiển thị các View
này là ứng dụng React trong thư mục `frontend/`.
"""
