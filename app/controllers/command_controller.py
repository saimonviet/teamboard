"""Hoàn tác / làm lại thao tác kéo thả của CHÍNH người dùng hiện tại."""

from fastapi import APIRouter

from app.controllers.dependencies import CommandHistoryDep, GuardedTaskServiceDep
from app.views.command import CommandHistoryRead, CommandResponse

router = APIRouter(prefix="/commands", tags=["commands"])


@router.get("/history", response_model=CommandHistoryRead)
async def get_history(history: CommandHistoryDep) -> CommandHistoryRead:
    return CommandHistoryRead(
        can_undo=history.can_undo,
        can_redo=history.can_redo,
        undo_stack=history.undo_descriptions(),
        redo_stack=history.redo_descriptions(),
    )


@router.post("/undo", response_model=CommandResponse)
async def undo(history: CommandHistoryDep, service: GuardedTaskServiceDep) -> CommandResponse:
    command, result = await history.undo(service)
    return CommandResponse(
        action="undo",
        description=command.description,
        result=result,
        can_undo=history.can_undo,
        can_redo=history.can_redo,
    )


@router.post("/redo", response_model=CommandResponse)
async def redo(history: CommandHistoryDep, service: GuardedTaskServiceDep) -> CommandResponse:
    command, result = await history.redo(service)
    return CommandResponse(
        action="redo",
        description=command.description,
        result=result,
        can_undo=history.can_undo,
        can_redo=history.can_redo,
    )
