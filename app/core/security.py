"""Băm mật khẩu (passlib/bcrypt) và tạo/giải mã JWT (PyJWT)."""

from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from passlib.context import CryptContext

from app.core.config import Settings, get_settings
from app.core.exceptions import AuthenticationError

_pwd_context = CryptContext(
    schemes=["bcrypt"],
    deprecated="auto",
    bcrypt__rounds=get_settings().bcrypt_rounds,
)

# Hash giả dùng khi email không tồn tại: vẫn chạy bcrypt để thời gian phản hồi
# không tiết lộ email nào đã đăng ký (chống timing attack / dò tài khoản).
_DUMMY_HASH = _pwd_context.hash("dummy-password-for-timing")


def hash_password(password: str) -> str:
    return _pwd_context.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    return _pwd_context.verify(password, hashed_password)


def verify_dummy_password(password: str) -> None:
    """Gọi khi không tìm thấy user, chỉ để tiêu tốn thời gian tương đương."""
    _pwd_context.verify(password, _DUMMY_HASH)


def create_access_token(
    subject: int | str,
    settings: Settings | None = None,
    expires_delta: timedelta | None = None,
) -> tuple[str, int]:
    """Tạo JWT access token. Trả về (token, số giây hết hạn)."""
    settings = settings or get_settings()
    delta = expires_delta or timedelta(minutes=settings.access_token_expire_minutes)
    now = datetime.now(timezone.utc)
    payload: dict[str, Any] = {
        "sub": str(subject),  # PyJWT yêu cầu "sub" là chuỗi
        "type": "access",
        "iat": now,
        "exp": now + delta,
    }
    token = jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
    return token, int(delta.total_seconds())


def decode_access_token(token: str, settings: Settings | None = None) -> dict[str, Any]:
    """Giải mã và xác thực chữ ký/hạn dùng của token; lỗi -> AuthenticationError (401)."""
    settings = settings or get_settings()
    try:
        payload: dict[str, Any] = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
            options={"require": ["sub", "exp"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise AuthenticationError("Token đã hết hạn") from exc
    except jwt.PyJWTError as exc:
        raise AuthenticationError("Token không hợp lệ") from exc

    if payload.get("type") != "access":
        raise AuthenticationError("Sai loại token")
    return payload
