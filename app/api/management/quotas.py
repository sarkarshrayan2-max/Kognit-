from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.auth import require_admin, require_super_admin
from app.core.database import get_db
from app.core.rate_limit import check_admin_rate_limit, get_client_ip
from app.models.usage import RoleQuotaConfig
from app.models.user import VALID_ROLES, User
from app.services.management.audit_service import record_audit_event
from app.services.management.permissions import can_modify_user
from app.services.management.quota_manager import resolve_effective_quota
from app.services.management.user_management import get_user_or_404

router = APIRouter(prefix="/quotas")


class QuotaConfigRequest(BaseModel):
    per_minute_limit: int = Field(ge=1, le=1000)
    per_day_limit: int = Field(ge=1, le=100000)


class UserQuotaOverrideRequest(BaseModel):
    quota_per_minute: int | None = Field(default=None, ge=1, le=1000)
    quota_per_day: int | None = Field(default=None, ge=1, le=100000)


@router.get("/roles")
def get_role_quotas(
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    rows = list(db.scalars(select(RoleQuotaConfig)).all())
    return {
        "role_quotas": [
            {
                "role": r.role,
                "per_minute_limit": r.per_minute_limit,
                "per_day_limit": r.per_day_limit,
            }
            for r in rows
        ]
    }


@router.put("/roles/{role}")
def update_role_quota(
    role: str,
    payload: QuotaConfigRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_sa: User = Depends(require_super_admin),
):
    norm_role = role.strip().lower()
    if norm_role not in VALID_ROLES:
        raise HTTPException(status_code=400, detail="Invalid role.")

    cfg = db.get(RoleQuotaConfig, norm_role)
    if cfg is None:
        cfg = RoleQuotaConfig(
            role=norm_role,
            per_minute_limit=payload.per_minute_limit,
            per_day_limit=payload.per_day_limit,
            updated_by=current_sa.id,
        )
        db.add(cfg)
    else:
        cfg.per_minute_limit = payload.per_minute_limit
        cfg.per_day_limit = payload.per_day_limit
        cfg.updated_by = current_sa.id
    db.commit()
    db.refresh(cfg)

    record_audit_event(
        db,
        action="quota.role_update",
        actor_user_id=current_sa.id,
        actor_role=current_sa.role,
        target_resource=f"role_quota:{norm_role}",
        ip_address=get_client_ip(request),
        details=payload.model_dump(),
    )
    return {
        "role": cfg.role,
        "per_minute_limit": cfg.per_minute_limit,
        "per_day_limit": cfg.per_day_limit,
    }


@router.put("/users/{user_id}")
def override_user_quota(
    user_id: str,
    payload: UserQuotaOverrideRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    check_admin_rate_limit(str(current_admin.id))
    target = get_user_or_404(db, user_id)
    if not can_modify_user(current_admin, target):
        raise HTTPException(
            status_code=403,
            detail="You do not have permission to modify this user's quota.",
        )

    target.quota_per_minute = payload.quota_per_minute
    target.quota_per_day = payload.quota_per_day
    db.commit()
    db.refresh(target)

    record_audit_event(
        db,
        action="quota.user_override",
        actor_user_id=current_admin.id,
        actor_role=current_admin.role,
        target_user_id=target.id,
        target_resource=f"user:{target.id}",
        ip_address=get_client_ip(request),
        details=payload.model_dump(),
    )
    return {
        "user_id": str(target.id),
        "effective_quota": resolve_effective_quota(db, target),
    }
