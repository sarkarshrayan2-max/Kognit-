import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.auth import require_admin, require_teacher_or_above
from app.core.database import get_db
from app.core.rate_limit import check_admin_rate_limit, get_client_ip
from app.models.audit_log import AuditLog
from app.models.user import User
from app.services.management.activity_tracker import get_recent_activity

router = APIRouter()


@router.get("/activity")
def list_activity(
    request: Request,
    student_id: str | None = Query(default=None),
    course_code: str | None = Query(default=None, max_length=50),
    days: int | None = Query(default=None, ge=1, le=90),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher_or_above),
):
    parsed_student = None
    if student_id:
        try:
            parsed_student = uuid.UUID(student_id)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid student_id UUID.")

    items = get_recent_activity(
        db,
        actor=current_user,
        student_id=parsed_student,
        course_code=course_code,
        days=days,
        limit=limit,
        ip_address=get_client_ip(request),
    )
    return {
        "activity": items,
        "count": len(items),
        "disclosure": "Authorized staff may view recent academic activity for educational support.",
    }


@router.get("/audit-logs")
def list_audit_logs(
    action: str | None = Query(default=None, max_length=128),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    check_admin_rate_limit(str(current_admin.id))
    stmt = select(AuditLog).order_by(AuditLog.created_at.desc())
    if action and action.strip():
        stmt = stmt.where(AuditLog.action == action.strip())
    rows = list(db.scalars(stmt.limit(limit)).all())
    return {
        "logs": [
            {
                "id": r.id,
                "actor_user_id": str(r.actor_user_id) if r.actor_user_id else None,
                "actor_role": r.actor_role,
                "action": r.action,
                "target_user_id": str(r.target_user_id) if r.target_user_id else None,
                "target_resource": r.target_resource,
                "ip_address": r.ip_address,
                "outcome": r.outcome,
                "details": r.details,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ],
        "count": len(rows),
    }
