"""Cấu hình ứng dụng, đọc từ biến môi trường / file .env (pydantic-settings)."""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Toàn bộ cấu hình của hệ thống. Không hardcode secret: JWT_SECRET_KEY bắt buộc phải có trong môi trường."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ----- Ứng dụng -----
    app_name: str = "Kanban Project Manager"
    app_env: str = "development"
    debug: bool = False
    api_prefix: str = "/api"
    cors_origins: str = "http://localhost:5173"

    # ----- Database -----
    database_url: str = "sqlite+aiosqlite:///./kanban.db"
    db_echo: bool = False

    # ----- JWT -----
    jwt_secret_key: str = Field(..., min_length=16)
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    bcrypt_rounds: int = Field(12, ge=4, le=16)  # test đặt 4 cho nhanh

    # ----- Command (undo/redo) -----
    undo_history_limit: int = 50

    # ----- Nhắc hạn -----
    deadline_reminder_interval_seconds: float = 300  # <= 0 để tắt tác vụ nền
    deadline_reminder_window_hours: float = 24  # nhắc khi còn <= số giờ này tới deadline

    # ----- Email -----
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = "no-reply@kanban.local"
    smtp_use_tls: bool = True

    @property
    def cors_origin_list(self) -> list[str]:
        """Tách chuỗi CORS_ORIGINS thành danh sách."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    """Trả về Settings dùng chung (cache) — dùng được làm FastAPI dependency."""
    return Settings()  # type: ignore[call-arg]
