import uuid
from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import Admin, require_role
from app.api.v1.auth import to_user_response
from app.models import RoleName, User
from app.schemas.auth import RoleGrantRequest, UserResponse, UserStatusRequest

router = APIRouter(prefix="/admin/users", tags=["admin"])

PlatformAdmin = Annotated[User, Depends(require_role(RoleName.PLATFORM_ADMIN))]


@router.post("/{user_id}/roles", response_model=UserResponse)
def grant_role(
    user_id: uuid.UUID, data: RoleGrantRequest, admin: Admin, actor: PlatformAdmin
) -> UserResponse:
    return to_user_response(admin.grant_role(actor, user_id, data.role))


@router.delete("/{user_id}/roles/{role}", response_model=UserResponse)
def revoke_role(
    user_id: uuid.UUID, role: RoleName, admin: Admin, actor: PlatformAdmin
) -> UserResponse:
    return to_user_response(admin.revoke_role(actor, user_id, role))


@router.patch("/{user_id}/status", response_model=UserResponse)
def change_status(
    user_id: uuid.UUID, data: UserStatusRequest, admin: Admin, actor: PlatformAdmin
) -> UserResponse:
    return to_user_response(admin.change_status(actor, user_id, data.status))
