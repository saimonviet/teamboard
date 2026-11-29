"""Bảng phân quyền theo vai trò trong dự án — nguồn sự thật duy nhất cho các Proxy.

Muốn đổi chính sách (vd: cho Member xóa task) chỉ cần sửa bảng ROLE_PERMISSIONS,
không phải sửa Service hay Controller.
"""

from enum import StrEnum

from app.model.entities import ProjectRole


class ProjectPermission(StrEnum):
    # Dự án & thành viên
    VIEW_PROJECT = "view_project"  # xem dự án, board, task
    UPDATE_PROJECT = "update_project"
    DELETE_PROJECT = "delete_project"
    MANAGE_MEMBERS = "manage_members"  # mời / xóa thành viên thường
    ASSIGN_ROLE = "assign_role"  # đổi vai trò, mời người với vai trò Manager
    # Task
    CREATE_TASK = "create_task"
    UPDATE_TASK = "update_task"
    DELETE_TASK = "delete_task"
    MOVE_TASK = "move_task"  # kéo thả / đổi trạng thái
    COMMENT_TASK = "comment_task"


_MEMBER_PERMISSIONS = frozenset(
    {
        ProjectPermission.VIEW_PROJECT,
        ProjectPermission.CREATE_TASK,
        ProjectPermission.UPDATE_TASK,
        ProjectPermission.MOVE_TASK,
        ProjectPermission.COMMENT_TASK,
    }
)

ROLE_PERMISSIONS: dict[ProjectRole, frozenset[ProjectPermission]] = {
    ProjectRole.OWNER: frozenset(ProjectPermission),
    ProjectRole.MANAGER: _MEMBER_PERMISSIONS
    | {
        ProjectPermission.UPDATE_PROJECT,
        ProjectPermission.MANAGE_MEMBERS,
        ProjectPermission.DELETE_TASK,
    },
    ProjectRole.MEMBER: _MEMBER_PERMISSIONS,
}


def has_permission(role: ProjectRole, permission: ProjectPermission) -> bool:
    return permission in ROLE_PERMISSIONS.get(role, frozenset())
