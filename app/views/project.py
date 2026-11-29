from datetime import datetime
from typing import Self

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator

from app.model.entities import ProjectMember, ProjectRole, TaskStatus
from app.views.user import UserPublic


# ---------- Input ----------
class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    description: str | None = Field(default=None, max_length=5000)


class ProjectUpdate(BaseModel):
    """Cập nhật một phần (PATCH): chỉ các trường được gửi lên mới bị thay đổi."""

    name: str | None = Field(default=None, min_length=1, max_length=150)
    description: str | None = Field(default=None, max_length=5000)

    @model_validator(mode="after")
    def _name_not_null(self) -> Self:
        if "name" in self.model_fields_set and self.name is None:
            raise ValueError("Tên dự án không được để trống")
        return self


class MemberAdd(BaseModel):
    email: EmailStr
    role: ProjectRole = ProjectRole.MEMBER


class MemberRoleUpdate(BaseModel):
    role: ProjectRole


# ---------- Output ----------
class ColumnRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    position: int
    status: TaskStatus


class BoardRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    columns: list[ColumnRead]


class MemberRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user: UserPublic
    role: ProjectRole
    joined_at: datetime


class ProjectRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None
    owner_id: int
    created_at: datetime
    updated_at: datetime


class ProjectSummary(ProjectRead):
    """Dùng cho danh sách "dự án của tôi": kèm vai trò của tôi trong dự án."""

    my_role: ProjectRole

    @classmethod
    def from_membership(cls, membership: ProjectMember) -> "ProjectSummary":
        base = ProjectRead.model_validate(membership.project).model_dump()
        return cls(**base, my_role=membership.role)


class ProjectDetail(ProjectRead):
    board: BoardRead | None
    members: list[MemberRead]
