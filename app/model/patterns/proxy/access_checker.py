from app.core.exceptions import NotFoundError, PermissionDeniedError
from app.model.entities import ProjectRole, User
from app.model.patterns.proxy.permissions import ProjectPermission, has_permission
from app.model.repositories.member_repository import ProjectMemberRepository
from app.model.repositories.project_repository import ProjectRepository


class ProjectAccessChecker:
    """Logic kiểm tra quyền dùng chung cho mọi Proxy (ProjectAccessProxy, TaskAccessProxy...)."""

    def __init__(
        self,
        project_repo: ProjectRepository,
        member_repo: ProjectMemberRepository,
        current_user: User,
    ) -> None:
        self._project_repo = project_repo
        self._member_repo = member_repo
        self.user = current_user

    async def get_role(self, project_id: int) -> ProjectRole:
        """Vai trò của người dùng hiện tại; 404 nếu dự án không tồn tại, 403 nếu không là thành viên."""
        membership = await self._member_repo.get_membership(project_id, self.user.id)
        if membership is not None:
            return membership.role
        if not await self._project_repo.exists(project_id):
            raise NotFoundError("Không tìm thấy dự án")
        raise PermissionDeniedError("Bạn không phải thành viên của dự án này")

    async def ensure(self, project_id: int, permission: ProjectPermission) -> ProjectRole:
        role = await self.get_role(project_id)
        if not has_permission(role, permission):
            raise PermissionDeniedError(
                f"Vai trò '{role.value}' không có quyền '{permission.value}'",
                details={"role": role.value, "permission": permission.value},
            )
        return role
