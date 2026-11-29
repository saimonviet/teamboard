"""Controller dự án & thành viên (MVC): nhận request, gọi Facade/Service (qua Proxy), trả View — không chứa nghiệp vụ."""

from fastapi import APIRouter, Query, status

from app.controllers.dependencies import CurrentUser, GuardedProjectServiceDep, ProjectFacadeDep, ProjectServiceDep
from app.model.entities import ActivityLog, Project, ProjectMember
from app.views.notification import ActivityRead
from app.views.project import (
    MemberAdd,
    MemberRead,
    MemberRoleUpdate,
    ProjectCreate,
    ProjectDetail,
    ProjectRead,
    ProjectSummary,
    ProjectUpdate,
)

router = APIRouter(prefix="/projects", tags=["projects"])


# ---------- Dự án ----------
@router.post("", response_model=ProjectDetail, status_code=status.HTTP_201_CREATED)
async def create_project(
    data: ProjectCreate, current_user: CurrentUser, facade: ProjectFacadeDep
) -> Project:
    """Tạo dự án qua Facade: tự tạo Board + 4 cột mặc định, người tạo là Owner."""
    return await facade.create_project(owner=current_user, data=data)


@router.get("", response_model=list[ProjectSummary])
async def list_my_projects(
    current_user: CurrentUser, service: ProjectServiceDep
) -> list[ProjectSummary]:
    """Danh sách dự án tôi tham gia. Không cần Proxy vì truy vấn đã lọc theo chính người dùng."""
    memberships = await service.list_projects_for_user(current_user.id)
    return [ProjectSummary.from_membership(m) for m in memberships]


@router.get("/{project_id}", response_model=ProjectDetail)
async def get_project(project_id: int, service: GuardedProjectServiceDep) -> Project:
    return await service.get_project(project_id)


@router.patch("/{project_id}", response_model=ProjectRead)
async def update_project(
    project_id: int, data: ProjectUpdate, service: GuardedProjectServiceDep
) -> Project:
    return await service.update_project(project_id, data)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(project_id: int, service: GuardedProjectServiceDep) -> None:
    await service.delete_project(project_id)


# ---------- Thành viên ----------
@router.get("/{project_id}/members", response_model=list[MemberRead])
async def list_members(project_id: int, service: GuardedProjectServiceDep) -> list[ProjectMember]:
    return await service.list_members(project_id)


@router.post(
    "/{project_id}/members", response_model=MemberRead, status_code=status.HTTP_201_CREATED
)
async def add_member(
    project_id: int, data: MemberAdd, service: GuardedProjectServiceDep
) -> ProjectMember:
    return await service.add_member(project_id, data)


@router.patch("/{project_id}/members/{user_id}", response_model=MemberRead)
async def change_member_role(
    project_id: int, user_id: int, data: MemberRoleUpdate, service: GuardedProjectServiceDep
) -> ProjectMember:
    return await service.change_member_role(project_id, user_id, data)


@router.delete("/{project_id}/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_member(project_id: int, user_id: int, service: GuardedProjectServiceDep) -> None:
    """Xóa thành viên; nếu user_id là chính mình thì là "rời dự án"."""
    await service.remove_member(project_id, user_id)


# ---------- Nhật ký hoạt động ----------
@router.get("/{project_id}/activity", response_model=list[ActivityRead])
async def list_activity(
    project_id: int,
    service: GuardedProjectServiceDep,
    limit: int = Query(default=50, ge=1, le=200),
) -> list[ActivityLog]:
    """Ai làm gì, lúc nào (mới nhất trước) — do ActivityLogHandler ghi từ domain event."""
    return await service.list_activity(project_id, limit)
