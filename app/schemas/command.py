from typing import Literal

from pydantic import BaseModel

from app.schemas.task import TaskMoveResult


class CommandResponse(BaseModel):
    action: Literal["undo", "redo"]
    description: str
    result: TaskMoveResult
    can_undo: bool
    can_redo: bool


class CommandHistoryRead(BaseModel):
    can_undo: bool
    can_redo: bool
    undo_stack: list[str]  # mới nhất trước
    redo_stack: list[str]
