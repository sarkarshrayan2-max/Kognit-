"""Account suspension, reactivation, and automatic expiry handling."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.user import User
from app.services.management.audit_service import record_audit_event
from app.services.management.permissions import can_modify_user, normalize_role


def count_active_super_admins(db: Session) -> int:
    return int(
        db.scalar(
            select(func.count(User.id)).where(
                User.role == "super_admin",
                User.account_status == "active",
            )
        )
        or 0
    )


def maybe_expire_suspension(db: Session, user: User) -> bool:
    """Automatically reactivate a user whose suspension has expired."""
    if (user.account_status or "active") != "suspended":
        return False
    if user.suspension_expires_at is None:
        return False
    now = datetime.now(timezone.utc)
    expires = user.suspension_expires_at
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
    if expires <= now:
        user.account_status = "active"
        user.suspension_reason = None
        user.suspended_by = None
        user.suspended_at = None
        user.suspension_expires_at = None
        db.commit()
        db.refresh(user)
        record_audit_event(
            db,
            action="user.suspension_auto_expired",
            target_user_id=user.id,
            target_resource=f"user:{user.id}",
            outcome="success",
        )
        return True
    return False


def ensure_account_active(db: Session, user: User) -> None:
    """Raise 403 if account is suspended, pending approval, or deactivated."""
    maybe_expire_suspension(db, user)
    account_status = (user.account_status or "active").lower()
    if account_status == "suspended":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                f"Account is suspended. Reason: {user.suspension_reason}"
                if user.suspension_reason
                else "Account is suspended. Contact an administrator."
            ),
        )
    if account_status == "pending_approval":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is pending administrator approval.",
        )
    if account_status == "deactivated":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account has been deactivated.",
        )


def suspend_user(
    db: Session,
    *,
    actor: User,
    target: User,
    reason: str,
    expires_at: datetime | None = None,
    ip_address: str | None = None,
) -> User:
    if not can_modify_user(actor, target):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to suspend this account.",
        )
    if actor.id == target.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot suspend your own account.",
        )
    if normalize_role(target.role) == "super_admin" and count_active_super_admins(db) <= 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot suspend the last active super_admin account.",
        )

    cleaned_reason = (reason or "").strip()
    if not cleaned_reason:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Suspension reason is required.",
        )

    if expires_at is not None and expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at is not None and expires_at <= datetime.now(timezone.utc):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Suspension expiry must be in the future.",
        )

    target.account_status = "suspended"
    target.suspension_reason = cleaned_reason[:1000]
    target.suspended_by = actor.id
    target.suspended_at = datetime.now(timezone.utc)
    target.suspension_expires_at = expires_at
    db.commit()
    db.refresh(target)

    record_audit_event(
        db,
        action="user.suspend",
        actor_user_id=actor.id,
        actor_role=actor.role,
        target_user_id=target.id,
        target_resource=f"user:{target.id}",
        ip_address=ip_address,
        details={
            "reason": cleaned_reason[:200],
            "expires_at": expires_at.isoformat() if expires_at else None,
        },
    )
    return target


def reactivate_user(
    db: Session,
    *,
    actor: User,
    target: User,
    ip_address: str | None = None,
) -> User:
    if not can_modify_user(actor, target):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to reactivate this account.",
        )

    target.account_status = "active"
    target.suspension_reason = None
    target.suspended_by = None
    target.suspended_at = None
    target.suspension_expires_at = None
    db.commit()
    db.refresh(target)

    record_audit_event(
        db,
        action="user.reactivate",
        actor_user_id=actor.id,
        actor_role=actor.role,
        target_user_id=target.id,
        target_resource=f"user:{target.id}",
        ip_address=ip_address,
    )
    return target
