from datetime import datetime

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.auth import require_admin
from app.core.database import get_db
from app.core.rate_limit import check_admin_rate_limit, get_client_ip
from app.models.user import User
from app.services.management.suspension import reactivate_user, suspend_user
from app.services.management.user_management import get_user_or_404, serialize_user

router = APIRouter(prefix="/suspensions")


class SuspendRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=1000)
    expires_at: datetime | None = None


@router.post("/{user_id}/suspend")
def suspend_account(
    user_id: str,
    payload: SuspendRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    check_admin_rate_limit(str(current_admin.id))
    target = get_user_or_404(db, user_id)
    updated = suspend_user(
        db,
        actor=current_admin,
        target=target,
        reason=payload.reason,
        expires_at=payload.expires_at,
        ip_address=get_client_ip(request),
    )
    return serialize_user(updated)


@router.post("/{user_id}/reactivate")
def reactivate_account(
    user_id: str,
    request: Request,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    check_admin_rate_limit(str(current_admin.id))
    target = get_user_or_404(db, user_id)
    updated = reactivate_user(
        db,
        actor=current_admin,
        target=target,
        ip_address=get_client_ip(request),
    )
    return serialize_user(updated)
