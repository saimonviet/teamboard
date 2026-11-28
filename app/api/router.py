"""Gom tất cả router con; main.py chỉ include router này."""

from fastapi import APIRouter

from app.api import auth, commands, health, notifications, projects, statistics, tasks, websocket

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(projects.router)
api_router.include_router(tasks.router)
api_router.include_router(commands.router)
api_router.include_router(statistics.router)
api_router.include_router(notifications.router)
api_router.include_router(websocket.router)
