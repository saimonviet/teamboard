from typing import Annotated

from fastapi import APIRouter, Depends, status
from fastapi.security import OAuth2PasswordRequestForm

from app.controllers.dependencies import AuthServiceDep, CurrentUser
from app.model.entities import User
from app.views.auth import LoginRequest, TokenResponse, UserRegister
from app.views.user import UserRead

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
async def register(data: UserRegister, auth_service: AuthServiceDep) -> User:
    return await auth_service.register(data)


@router.post("/login", response_model=TokenResponse)
async def login(data: LoginRequest, auth_service: AuthServiceDep) -> TokenResponse:
    """Đăng nhập bằng JSON (dùng cho frontend)."""
    return await auth_service.login(data.email, data.password)


@router.post("/token", response_model=TokenResponse, include_in_schema=True)
async def login_form(
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
    auth_service: AuthServiceDep,
) -> TokenResponse:
    """Đăng nhập dạng form OAuth2 (nút Authorize của Swagger). Trường `username` là email."""
    return await auth_service.login(form.username, form.password)


@router.get("/me", response_model=UserRead)
async def me(current_user: CurrentUser) -> User:
    return current_user
