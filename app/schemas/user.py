from datetime import datetime

from pydantic import BaseModel, ConfigDict


class UserPublic(BaseModel):
    """Thông tin user được phép hiển thị cho thành viên khác."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str


class UserRead(UserPublic):
    """Thông tin đầy đủ của chính người dùng đang đăng nhập."""

    is_active: bool
    created_at: datetime
