from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.auth import require_admin
from app.core.database import get_db
from app.core.rate_limit import check_admin_rate_limit, get_client_ip
from app.models.user import VALID_ROLES, User
from app.services.management.user_management import (
    assign_role,
    get_user_or_404,
    serialize_user,
)

router = APIRouter(prefix="/roles")


class RoleUpdateRequest(BaseModel):
    role: str = Field(pattern="^(super_admin|admin|teacher|student)$")


@router.get("")
def list_roles(current_admin: User = Depends(require_admin)):
    return {
        "roles": list(VALID_ROLES),
    }


@router.put("/{user_id}")
def update_user_role(
    user_id: str,
    payload: RoleUpdateRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    check_admin_rate_limit(str(current_admin.id))
    target = get_user_or_404(db, user_id)
    updated = assign_role(
        db,
        actor=current_admin,
        target=target,
        new_role=payload.role,
        ip_address=get_client_ip(request),
    )
    return serialize_user(updated)
