"""Endpoint health check: kiểm tra app sống và kết nối DB hoạt động."""

from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.schemas.health import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health_check(
    response: Response,
    db: Annotated[AsyncSession, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> HealthResponse:
    """Trả 200 nếu DB phản hồi, 503 nếu không kết nối được DB."""
    db_status: str = "ok"
    try:
        await db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        db_status = "unavailable"
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return HealthResponse(
        status="ok" if db_status == "ok" else "degraded",
        app=settings.app_name,
        environment=settings.app_env,
        database=db_status,  # type: ignore[arg-type]
    )
