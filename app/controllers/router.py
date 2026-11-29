"""Bảng định tuyến: gom router của mọi Controller; main.py chỉ include router này."""

from fastapi import APIRouter

from app.controllers import (
    auth_controller,
    command_controller,
    health_controller,
    notification_controller,
    project_controller,
    realtime_controller,
    statistics_controller,
    task_controller,
)

api_router = APIRouter()
for controller in (
    health_controller,
    auth_controller,
    project_controller,
    task_controller,
    command_controller,
    statistics_controller,
    notification_controller,
    realtime_controller,
):
    api_router.include_router(controller.router)
