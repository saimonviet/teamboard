"""
Pattern: Proxy — phần "Subject" và "RealSubject"
- AbstractProjectService (Subject): interface chung cho các thao tác trong phạm vi một dự án.
- ProjectService (RealSubject): làm nghiệp vụ thật, KHÔNG kiểm tra vai trò.
- ProjectAccessProxy (Proxy, ở app/model/patterns/proxy): cùng interface, kiểm tra quyền rồi mới ủy quyền cho ProjectService.
Lý do: tách "ai được làm" khỏi "làm như thế nào"; Controller chỉ biết AbstractProjectService.

ProjectService vẫn giữ các ràng buộc DỮ LIỆU (không xóa chủ dự án, không trùng thành viên...)
vì chúng đúng với mọi người gọi, kể cả khi không đi qua Proxy.
"""

from abc import ABC, abstractmethod

from app.core.exceptions import BusinessRuleError, ConflictError, NotFoundError
from app.model.events.domain_events import MemberAdded
from app.model.entities import ActivityLog, Project, ProjectMember, ProjectRole
from app.model.patterns.observer import EventBus
from app.model.repositories.activity_log_repository import ActivityLogRepository
from app.model.repositories.member_repository import ProjectMemberRepository
from app.model.repositories.project_repository import ProjectRepository
from app.model.repositories.unit_of_work import UnitOfWork
from app.model.repositories.user_repository import UserRepository
from app.views.project import MemberAdd, MemberRoleUpdate, ProjectUpdate


class AbstractProjectService(ABC):
    """Subject: các thao tác cần kiểm soát quyền trong một dự án."""

    @abstractmethod
    async def get_project(self, project_id: int) -> Project: ...

    @abstractmethod
    async def update_project(self, project_id: int, data: ProjectUpdate) -> Project: ...

    @abstractmethod
    async def delete_project(self, project_id: int) -> None: ...

    @abstractmethod
    async def list_members(self, project_id: int) -> list[ProjectMember]: ...

    @abstractmethod
    async def add_member(self, project_id: int, data: MemberAdd) -> ProjectMember: ...

    @abstractmethod
    async def change_member_role(
        self, project_id: int, user_id: int, data: MemberRoleUpdate
    ) -> ProjectMember: ...

    @abstractmethod
    async def remove_member(self, project_id: int, user_id: int) -> None: ...

    @abstractmethod
    async def list_activity(self, project_id: int, limit: int = 50) -> list[ActivityLog]: ...


class ProjectService(AbstractProjectService):
    """RealSubject: nghiệp vụ dự án & thành viên, truy cập dữ liệu qua Repository."""

    def __init__(
        self,
        project_repo: ProjectRepository,
        member_repo: ProjectMemberRepository,
        user_repo: UserRepository,
        uow: UnitOfWork,
        activity_repo: ActivityLogRepository | None = None,
        event_bus: EventBus | None = None,
        actor_id: int | None = None,
    ) -> None:
        self.project_repo = project_repo
        self.member_repo = member_repo
        self.user_repo = user_repo
        self.uow = uow
        self.activity_repo = activity_repo or ActivityLogRepository(project_repo.session)
        self.events = event_bus or EventBus()
        self.actor_id = actor_id

    # ----- Truy vấn không cần Proxy (đã lọc theo chính người dùng) -----
    async def list_projects_for_user(self, user_id: int) -> list[ProjectMember]:
        return await self.project_repo.list_memberships_of_user(user_id)

    # ----- Dự án -----
    async def get_project(self, project_id: int) -> Project:
        project = await self.project_repo.get_detail(project_id)
        if project is None:
            raise NotFoundError("Không tìm thấy dự án")
        return project

    async def update_project(self, project_id: int, data: ProjectUpdate) -> Project:
        project = await self._get_project_or_404(project_id)
        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(project, field, value)
        await self.uow.commit()
        return project

    async def delete_project(self, project_id: int) -> None:
        project = await self._get_project_or_404(project_id)
        # Board, cột, task, nhãn, thành viên... bị xóa theo bằng ON DELETE CASCADE ở DB
        await self.project_repo.delete(project)
        await self.uow.commit()

    # ----- Thành viên -----
    async def list_members(self, project_id: int) -> list[ProjectMember]:
        await self._get_project_or_404(project_id)
        return await self.member_repo.list_by_project(project_id)

    async def add_member(self, project_id: int, data: MemberAdd) -> ProjectMember:
        project = await self._get_project_or_404(project_id)
        if data.role == ProjectRole.OWNER:
            raise BusinessRuleError("Mỗi dự án chỉ có một chủ sở hữu, không thể thêm Owner")

        user = await self.user_repo.get_by_email(data.email)
        if user is None:
            raise NotFoundError("Không tìm thấy người dùng với email này")
        if await self.member_repo.get_membership(project_id, user.id) is not None:
            raise ConflictError("Người dùng đã là thành viên của dự án")

        member = ProjectMember(project_id=project_id, user_id=user.id, role=data.role, user=user)
        await self.member_repo.add(member)
        await self.uow.commit()

        await self.events.publish(
            MemberAdded(
                project_id=project_id,
                actor_id=self.actor_id,
                user_id=user.id,
                role=data.role,
                project_name=project.name,
            )
        )
        return member

    async def change_member_role(
        self, project_id: int, user_id: int, data: MemberRoleUpdate
    ) -> ProjectMember:
        member = await self._get_member_or_404(project_id, user_id)
        if member.role == ProjectRole.OWNER:
            raise BusinessRuleError("Không thể đổi vai trò của chủ dự án")
        if data.role == ProjectRole.OWNER:
            raise BusinessRuleError("Không thể gán vai trò Owner (mỗi dự án chỉ có một chủ)")

        member.role = data.role
        await self.uow.commit()
        return member

    async def remove_member(self, project_id: int, user_id: int) -> None:
        member = await self._get_member_or_404(project_id, user_id)
        if member.role == ProjectRole.OWNER:
            raise BusinessRuleError("Không thể xóa chủ dự án khỏi dự án")
        await self.member_repo.delete(member)
        await self.uow.commit()

    # ----- Nhật ký hoạt động (do ActivityLogHandler ghi) -----
    async def list_activity(self, project_id: int, limit: int = 50) -> list[ActivityLog]:
        await self._get_project_or_404(project_id)
        return await self.activity_repo.list_by_project(project_id, limit)

    # ----- Helpers -----
    async def _get_project_or_404(self, project_id: int) -> Project:
        project = await self.project_repo.get(project_id)
        if project is None:
            raise NotFoundError("Không tìm thấy dự án")
        return project

    async def _get_member_or_404(self, project_id: int, user_id: int) -> ProjectMember:
        member = await self.member_repo.get_membership(project_id, user_id)
        if member is None:
            raise NotFoundError("Người dùng không phải thành viên của dự án")
        return member
