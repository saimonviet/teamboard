"""View (MVC) — presenter: chuyển Task entity + TaskComponent (Composite) thành view model trả về client."""

from collections import defaultdict
from collections.abc import Sequence

from app.model.entities import Board, Task
from app.model.patterns.composite import TaskComponent
from app.model.patterns.state import TaskLifecycle
from app.views.task import BoardColumnView, BoardView, TaskCard, TaskDetail, TaskNode
from app.views.user import UserPublic


def _round(value: float) -> float:
    return round(value, 1)


def build_task_node(component: TaskComponent) -> TaskNode:
    task = component.task
    return TaskNode(
        id=task.id,
        title=task.title,
        task_type=task.task_type,
        status=task.status,
        progress=_round(component.progress()),
        subtasks=[build_task_node(child) for child in component.children()],
    )


def build_task_card(component: TaskComponent) -> TaskCard:
    task = component.task
    return TaskCard(
        id=task.id,
        title=task.title,
        task_type=task.task_type,
        priority=task.priority,
        status=task.status,
        position=task.position,
        parent_id=task.parent_id,
        deadline=task.deadline,
        assignee=UserPublic.model_validate(task.assignee) if task.assignee else None,
        subtask_count=len(component.children()),
        completed_subtask_count=component.completed_children(),
        progress=_round(component.progress()),
        allowed_statuses=TaskLifecycle(task).allowed_next(),
    )


def build_task_detail(component: TaskComponent) -> TaskDetail:
    task = component.task
    return TaskDetail(
        id=task.id,
        project_id=task.project_id,
        column_id=task.column_id,
        parent_id=task.parent_id,
        title=task.title,
        description=task.description,
        task_type=task.task_type,
        priority=task.priority,
        status=task.status,
        position=task.position,
        deadline=task.deadline,
        completed_at=task.completed_at,
        creator_id=task.creator_id,
        assignee=UserPublic.model_validate(task.assignee) if task.assignee else None,
        created_at=task.created_at,
        updated_at=task.updated_at,
        progress=_round(component.progress()),
        allowed_statuses=TaskLifecycle(task).allowed_next(),
        subtasks=[build_task_node(child) for child in component.children()],
    )


def build_board_view(
    board: Board, tasks: Sequence[Task], forest: dict[int, TaskComponent]
) -> BoardView:
    by_column: dict[int | None, list[Task]] = defaultdict(list)
    for task in tasks:
        by_column[task.column_id].append(task)

    return BoardView(
        id=board.id,
        project_id=board.project_id,
        name=board.name,
        columns=[
            BoardColumnView(
                id=column.id,
                name=column.name,
                position=column.position,
                status=column.status,
                tasks=[
                    build_task_card(forest[t.id])
                    for t in sorted(by_column.get(column.id, []), key=lambda t: (t.position, t.id))
                ],
            )
            for column in sorted(board.columns, key=lambda c: c.position)
        ],
    )
