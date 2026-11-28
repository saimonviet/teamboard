from datetime import timedelta

from httpx import AsyncClient

from app.core.security import create_access_token
from tests.conftest import RegisterUser


async def test_register_returns_user_without_password(client: AsyncClient) -> None:
    response = await client.post(
        "/api/auth/register",
        json={"email": "An@Example.com", "password": "secret123", "full_name": "  Nguyễn An "},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "an@example.com"  # chuẩn hóa chữ thường
    assert body["full_name"] == "Nguyễn An"
    assert "password" not in body and "hashed_password" not in body


async def test_register_duplicate_email_returns_409(
    client: AsyncClient, register_user: RegisterUser
) -> None:
    await register_user("dup@example.com")
    response = await client.post(
        "/api/auth/register",
        json={"email": "DUP@example.com", "password": "secret123", "full_name": "X"},
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "conflict"


async def test_register_validates_password_length(client: AsyncClient) -> None:
    response = await client.post(
        "/api/auth/register",
        json={"email": "short@example.com", "password": "123", "full_name": "X"},
    )
    assert response.status_code == 422


async def test_login_wrong_password_and_unknown_email_return_same_401(
    client: AsyncClient, register_user: RegisterUser
) -> None:
    await register_user("user@example.com")
    wrong = await client.post("/api/auth/login", json={"email": "user@example.com", "password": "nope-nope"})
    unknown = await client.post("/api/auth/login", json={"email": "ghost@example.com", "password": "secret123"})

    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json()["error"]["message"] == unknown.json()["error"]["message"]
    assert wrong.headers["www-authenticate"] == "Bearer"


async def test_login_form_endpoint_for_swagger(client: AsyncClient, register_user: RegisterUser) -> None:
    await register_user("form@example.com")
    response = await client.post(
        "/api/auth/token", data={"username": "form@example.com", "password": "secret123"}
    )
    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"


async def test_me_requires_valid_token(client: AsyncClient, register_user: RegisterUser) -> None:
    user = await register_user("me@example.com")

    ok = await client.get("/api/auth/me", headers=user.headers)
    assert ok.status_code == 200
    assert ok.json()["id"] == user.id

    missing = await client.get("/api/auth/me")
    assert missing.status_code == 401

    garbage = await client.get("/api/auth/me", headers={"Authorization": "Bearer abc.def.ghi"})
    assert garbage.status_code == 401


async def test_expired_token_rejected(client: AsyncClient, register_user: RegisterUser) -> None:
    user = await register_user("old@example.com")
    token, _ = create_access_token(user.id, expires_delta=timedelta(seconds=-1))
    response = await client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401
    assert response.json()["error"]["message"] == "Token đã hết hạn"
