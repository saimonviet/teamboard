"""Exception nghiệp vụ tùy chỉnh. Mỗi lớp gắn sẵn mã HTTP; handler ở app/controllers/error_handlers.py chuyển thành JSON."""

from typing import Any


class AppError(Exception):
    """Lớp gốc cho mọi lỗi nghiệp vụ của ứng dụng."""

    status_code: int = 400
    code: str = "app_error"

    def __init__(self, message: str, *, details: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or {}


class BusinessRuleError(AppError):
    """Vi phạm quy tắc nghiệp vụ (vd: xóa chủ dự án)."""

    status_code = 400
    code = "business_rule_violation"


class AuthenticationError(AppError):
    """Chưa đăng nhập / token sai / hết hạn."""

    status_code = 401
    code = "authentication_failed"


class PermissionDeniedError(AppError):
    """Đã đăng nhập nhưng không đủ quyền (do ProjectAccessProxy ném ra)."""

    status_code = 403
    code = "permission_denied"


class NotFoundError(AppError):
    status_code = 404
    code = "not_found"


class ConflictError(AppError):
    """Dữ liệu bị trùng (email, thành viên đã tồn tại...)."""

    status_code = 409
    code = "conflict"


class NothingToUndoError(AppError):
    """Lịch sử command rỗng: không có gì để hoàn tác / làm lại."""

    status_code = 409
    code = "nothing_to_undo"


class InvalidTransitionError(AppError):
    """Chuyển trạng thái task không hợp lệ (do State pattern ném ra)."""

    status_code = 409
    code = "invalid_transition"
