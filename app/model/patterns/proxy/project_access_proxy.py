"""
Pattern: Proxy (Protection Proxy)
- Subject: AbstractProjectService (app/model/services/project_service.py)
- RealSubject: ProjectService — làm nghiệp vụ thật.
- Proxy: ProjectAccessProxy — cùng interface với Subject; mỗi lời gọi đều kiểm tra vai trò
  của người dùng hiện tại trong dự án, đủ quyền mới chuyển tiếp cho RealSubject.
Lý do dùng: logic phân quyền nằm tập trung một chỗ, ProjectService không bị trộn code
kiểm tra quyền, và Controller không biết mình đang gọi Proxy (DI trả về AbstractProjectService).
"""

from app.core.exceptions import PermissionDeniedError
from app.model.entities import ActivityLog, Project, ProjectMember, ProjectRole, User
from app.model.patterns.proxy.access_checker import ProjectAccessChecker
from app.model.patterns.proxy.permissions import ProjectPermission
from app.model.repositories.member_repository import ProjectMemberRepository
from app.model.repositories.project_repository import ProjectRepository
from app.views.project import MemberAdd, MemberRoleUpdate, ProjectUpdate
from app.model.services.project_service import AbstractProjectService


class ProjectAccessProxy(AbstractProjectService):
    """Proxy kiểm tra quyền theo vai trò (Owner/Manager/Member) trước khi thao tác trên dự án."""

    def __init__(
        self,
        real_service: AbstractProjectService,
        project_repo: ProjectRepository,
        member_repo: ProjectMemberRepository,
        current_user: User,
    ) -> None:
        self._real = real_service
        self._member_repo = member_repo
        self._user = current_user
        self._checker = ProjectAccessChecker(project_repo, member_repo, current_user)

    # ----- Kiểm tra quyền (logic dùng chung nằm ở ProjectAccessChecker) -----
    async def get_role(self, project_id: int) -> ProjectRole:
        return await self._checker.get_role(project_id)

    async def ensure(self, project_id: int, permission: ProjectPermission) -> ProjectRole:
        return await self._checker.ensure(project_id, permission)

    # ----- Dự án -----
    async def get_project(self, project_id: int) -> Project:
        await self.ensure(project_id, ProjectPermission.VIEW_PROJECT)
        return await self._real.get_project(project_id)

    async def update_project(self, project_id: int, data: ProjectUpdate) -> Project:
        await self.ensure(project_id, ProjectPermission.UPDATE_PROJECT)
        return await self._real.update_project(project_id, data)

    async def delete_project(self, project_id: int) -> None:
        await self.ensure(project_id, ProjectPermission.DELETE_PROJECT)
        await self._real.delete_project(project_id)

    # ----- Thành viên -----
    async def list_members(self, project_id: int) -> list[ProjectMember]:
        await self.ensure(project_id, ProjectPermission.VIEW_PROJECT)
        return await self._real.list_members(project_id)

    async def add_member(self, project_id: int, data: MemberAdd) -> ProjectMember:
        await self.ensure(project_id, ProjectPermission.MANAGE_MEMBERS)
        if data.role != ProjectRole.MEMBER:
            # Mời người với vai trò cao hơn Member = gán vai trò -> chỉ Owner
            await self.ensure(project_id, ProjectPermission.ASSIGN_ROLE)
        return await self._real.add_member(project_id, data)

    async def change_member_role(
        self, project_id: int, user_id: int, data: MemberRoleUpdate
    ) -> ProjectMember:
        await self.ensure(project_id, ProjectPermission.ASSIGN_ROLE)
        return await self._real.change_member_role(project_id, user_id, data)

    async def remove_member(self, project_id: int, user_id: int) -> None:
        if user_id == self._user.id:
            # Tự rời dự án: chỉ cần là thành viên (Service sẽ chặn Owner tự rời)
            await self.ensure(project_id, ProjectPermission.VIEW_PROJECT)
            return await self._real.remove_member(project_id, user_id)

        role = await self.ensure(project_id, ProjectPermission.MANAGE_MEMBERS)
        await self._check_manager_target(project_id, user_id, role)
        await self._real.remove_member(project_id, user_id)

    async def list_activity(self, project_id: int, limit: int = 50) -> list[ActivityLog]:
        await self.ensure(project_id, ProjectPermission.VIEW_PROJECT)
        return await self._real.list_activity(project_id, limit)

    async def _check_manager_target(self, project_id: int, user_id: int, role: ProjectRole) -> None:
        """Manager chỉ được xóa người có vai trò Member."""
        target = await self._member_repo.get_membership(project_id, user_id)
        if role != ProjectRole.OWNER and target is not None and target.role != ProjectRole.MEMBER:
            raise PermissionDeniedError("Manager chỉ được xóa thành viên có vai trò Member")
