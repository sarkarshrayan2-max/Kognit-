"""User management service: CRUD, search, role assignment, and Super Admin safeguards."""

from __future__ import annotations

import uuid

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.user import VALID_ACCOUNT_STATUSES, VALID_ROLES, User
from app.services.management.audit_service import record_audit_event
from app.services.management.permissions import (
    can_manage_role,
    can_modify_user,
    normalize_role,
)
from app.services.management.suspension import count_active_super_admins


def serialize_user(user: User) -> dict:
    return {
        "id": str(user.id),
        "email": user.email,
        "name": user.name,
        "role": user.role,
        "account_status": user.account_status or "active",
        "email_verified": bool(user.email_verified),
        "suspension_reason": user.suspension_reason,
        "suspended_by": str(user.suspended_by) if user.suspended_by else None,
        "suspended_at": user.suspended_at.isoformat() if user.suspended_at else None,
        "suspension_expires_at": (
            user.suspension_expires_at.isoformat() if user.suspension_expires_at else None
        ),
        "quota_per_minute": user.quota_per_minute,
        "quota_per_day": user.quota_per_day,
        "last_login_at": user.last_login_at.isoformat() if user.last_login_at else None,
        "created_at": user.created_at.isoformat() if user.created_at else None,
        "updated_at": user.updated_at.isoformat() if user.updated_at else None,
    }


def list_users(
    db: Session,
    *,
    search: str | None = None,
    role: str | None = None,
    account_status: str | None = None,
    page: int = 1,
    page_size: int = 25,
) -> dict:
    page = max(1, page)
    page_size = max(1, min(page_size, 100))

    stmt = select(User)
    count_stmt = select(func.count(User.id))

    if search and search.strip():
        pattern = f"%{search.strip()}%"
        cond = or_(User.email.ilike(pattern), User.name.ilike(pattern))
        stmt = stmt.where(cond)
        count_stmt = count_stmt.where(cond)

    if role and role.strip():
        normalized = role.strip().lower()
        if normalized in VALID_ROLES:
            stmt = stmt.where(User.role == normalized)
            count_stmt = count_stmt.where(User.role == normalized)

    if account_status and account_status.strip():
        st = account_status.strip().lower()
        if st in VALID_ACCOUNT_STATUSES:
            stmt = stmt.where(User.account_status == st)
            count_stmt = count_stmt.where(User.account_status == st)

    total = int(db.scalar(count_stmt) or 0)
    users = list(
        db.scalars(
            stmt.order_by(User.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
    )
    return {
        "users": [serialize_user(u) for u in users],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


def get_user_or_404(db: Session, user_id: str | uuid.UUID) -> User:
    try:
        parsed = user_id if isinstance(user_id, uuid.UUID) else uuid.UUID(str(user_id))
    except (ValueError, TypeError):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    user = db.get(User, parsed)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    return user


def create_user(
    db: Session,
    *,
    actor: User,
    email: str,
    name: str | None,
    password_hash: str,
    role: str = "student",
    email_verified: bool = True,
    ip_address: str | None = None,
) -> User:
    target_role = (role or "student").strip().lower()
    if target_role not in VALID_ROLES:
        raise HTTPException(status_code=400, detail=f"Invalid role: {target_role}")
    if not can_manage_role(actor.role, target_role):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Role '{actor.role}' cannot create '{target_role}' accounts.",
        )

    normalized_email = email.strip().lower()
    existing = db.scalar(select(User).where(User.email == normalized_email))
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email is already registered.")

    user = User(
        email=normalized_email,
        name=name.strip() if name else None,
        password_hash=password_hash,
        role=target_role,
        account_status="active",
        email_verified=email_verified,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    record_audit_event(
        db,
        action="user.create",
        actor_user_id=actor.id,
        actor_role=actor.role,
        target_user_id=user.id,
        target_resource=f"user:{user.id}",
        ip_address=ip_address,
        details={"role": target_role},
    )
    return user


def assign_role(
    db: Session,
    *,
    actor: User,
    target: User,
    new_role: str,
    ip_address: str | None = None,
) -> User:
    target_role = (new_role or "").strip().lower()
    if target_role not in VALID_ROLES:
        raise HTTPException(status_code=400, detail=f"Invalid role: {target_role}")
    if not can_modify_user(actor, target):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to modify this user's role.",
        )
    if not can_manage_role(actor.role, target_role):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Role '{actor.role}' cannot assign role '{target_role}'.",
        )
    old_role = normalize_role(target.role)
    if old_role == "super_admin" and target_role != "super_admin":
        if count_active_super_admins(db) <= 1:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot demote the last active super_admin account.",
            )

    target.role = target_role
    db.commit()
    db.refresh(target)

    record_audit_event(
        db,
        action="user.role_change",
        actor_user_id=actor.id,
        actor_role=actor.role,
        target_user_id=target.id,
        target_resource=f"user:{target.id}",
        ip_address=ip_address,
        details={"old_role": old_role, "new_role": target_role},
    )
    return target


def deactivate_user(
    db: Session,
    *,
    actor: User,
    target: User,
    ip_address: str | None = None,
) -> User:
    if not can_modify_user(actor, target):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to deactivate this user.",
        )
    if actor.id == target.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot deactivate your own account.",
        )
    if normalize_role(target.role) == "super_admin" and count_active_super_admins(db) <= 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot deactivate the last active super_admin account.",
        )

    target.account_status = "deactivated"
    db.commit()
    db.refresh(target)

    record_audit_event(
        db,
        action="user.deactivate",
        actor_user_id=actor.id,
        actor_role=actor.role,
        target_user_id=target.id,
        target_resource=f"user:{target.id}",
        ip_address=ip_address,
    )
    return target
