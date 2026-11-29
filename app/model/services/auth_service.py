from sqlalchemy.exc import IntegrityError

from app.core.config import Settings
from app.core.exceptions import AuthenticationError, ConflictError
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_dummy_password,
    verify_password,
)
from app.model.entities import User
from app.model.repositories.unit_of_work import UnitOfWork
from app.model.repositories.user_repository import UserRepository
from app.views.auth import TokenResponse, UserRegister


class AuthService:
    """Đăng ký, đăng nhập và xác định người dùng từ JWT."""

    def __init__(self, user_repo: UserRepository, uow: UnitOfWork, settings: Settings) -> None:
        self.user_repo = user_repo
        self.uow = uow
        self.settings = settings

    async def register(self, data: UserRegister) -> User:
        email = data.email.lower()
        if await self.user_repo.get_by_email(email) is not None:
            raise ConflictError("Email đã được sử dụng")

        user = User(email=email, full_name=data.full_name, hashed_password=hash_password(data.password))
        try:
            await self.user_repo.add(user)
            await self.uow.commit()
        except IntegrityError as exc:  # hai request đăng ký cùng email đồng thời
            await self.uow.rollback()
            raise ConflictError("Email đã được sử dụng") from exc
        return user

    async def login(self, email: str, password: str) -> TokenResponse:
        user = await self.user_repo.get_by_email(email)
        if user is None:
            verify_dummy_password(password)
            raise AuthenticationError("Email hoặc mật khẩu không đúng")
        if not verify_password(password, user.hashed_password):
            raise AuthenticationError("Email hoặc mật khẩu không đúng")
        if not user.is_active:
            raise AuthenticationError("Tài khoản đã bị khóa")

        token, expires_in = create_access_token(user.id, self.settings)
        return TokenResponse(access_token=token, expires_in=expires_in)

    async def get_user_from_token(self, token: str) -> User:
        payload = decode_access_token(token, self.settings)
        try:
            user_id = int(payload["sub"])
        except (KeyError, ValueError) as exc:
            raise AuthenticationError("Token không hợp lệ") from exc

        user = await self.user_repo.get(user_id)
        if user is None or not user.is_active:
            raise AuthenticationError("Người dùng không tồn tại hoặc đã bị khóa")
        return user
