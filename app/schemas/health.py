from typing import Literal

from pydantic import BaseModel


class HealthResponse(BaseModel):
    """Kết quả kiểm tra sức khỏe hệ thống."""

    status: Literal["ok", "degraded"]
    app: str
    environment: str
    database: Literal["ok", "unavailable"]
