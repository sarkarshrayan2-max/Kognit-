import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException

from app.api.auth import require_admin, require_super_admin, require_teacher_or_above
from app.models.user import User
from app.services.management.permissions import (
    can_manage_role,
    can_modify_user,
    can_upload_to_course,
)
from app.services.management.suspension import (
    ensure_account_active,
    maybe_expire_suspension,
    reactivate_user,
    suspend_user,
)
from app.services.management.user_management import assign_role, create_user, deactivate_user


def _user(role: str, status: str = "active", **kwargs) -> User:
    return User(
        id=uuid.uuid4(),
        email=f"{role}-{uuid.uuid4().hex[:6]}@example.com",
        name=role,
        password_hash="hashed",
        role=role,
        account_status=status,
        **kwargs,
    )


def test_four_role_hierarchy_and_manage_rules():
    assert can_manage_role("super_admin", "super_admin")
    assert can_manage_role("super_admin", "admin")
    assert can_manage_role("super_admin", "teacher")
    assert can_manage_role("super_admin", "student")

    assert not can_manage_role("admin", "super_admin")
    assert not can_manage_role("admin", "admin")
    assert can_manage_role("admin", "teacher")
    assert can_manage_role("admin", "student")

    assert not can_manage_role("teacher", "student")
    assert not can_manage_role("student", "student")

    sa = _user("super_admin")
    adm = _user("admin")
    tch = _user("teacher")
    stu = _user("student")
    assert can_modify_user(sa, adm)
    assert not can_modify_user(adm, sa)
    assert not can_modify_user(adm, _user("admin"))
    assert can_modify_user(adm, tch)
    assert can_modify_user(adm, stu)


def test_role_dependencies():
    sa = _user("super_admin")
    adm = _user("admin")
    tch = _user("teacher")
    stu = _user("student")

    assert require_super_admin(sa) is sa
    with pytest.raises(HTTPException) as exc:
        require_super_admin(adm)
    assert exc.value.status_code == 403

    assert require_admin(sa) is sa
    assert require_admin(adm) is adm
    with pytest.raises(HTTPException):
        require_admin(tch)

    assert require_teacher_or_above(tch) is tch
    with pytest.raises(HTTPException):
        require_teacher_or_above(stu)


def test_last_active_super_admin_protected(monkeypatch):
    monkeypatch.setattr("app.services.management.suspension.count_active_super_admins", lambda _db: 1)
    monkeypatch.setattr("app.services.management.user_management.count_active_super_admins", lambda _db: 1)
    monkeypatch.setattr("app.services.management.suspension.record_audit_event", lambda *a, **k: None)
    monkeypatch.setattr("app.services.management.user_management.record_audit_event", lambda *a, **k: None)

    sa1 = _user("super_admin")
    sa2 = _user("super_admin")
    db = MagicMock()

    with pytest.raises(HTTPException) as exc_demote:
        assign_role(db, actor=sa2, target=sa1, new_role="admin")
    assert exc_demote.value.status_code == 400

    with pytest.raises(HTTPException) as exc_susp:
        suspend_user(db, actor=sa2, target=sa1, reason="Testing safeguard")
    assert exc_susp.value.status_code == 400

    with pytest.raises(HTTPException) as exc_deact:
        deactivate_user(db, actor=sa2, target=sa1)
    assert exc_deact.value.status_code == 400


def test_admin_cannot_create_super_admin_or_escalate():
    adm = _user("admin")
    stu = _user("student")
    db = MagicMock()

    with pytest.raises(HTTPException) as exc1:
        create_user(db, actor=adm, email="x@example.com", name="X", password_hash="h", role="super_admin")
    assert exc1.value.status_code == 403

    with pytest.raises(HTTPException) as exc2:
        assign_role(db, actor=adm, target=stu, new_role="super_admin")
    assert exc2.value.status_code == 403


def test_suspension_blocks_and_auto_expires(monkeypatch):
    monkeypatch.setattr("app.services.management.suspension.record_audit_event", lambda *a, **k: None)
    db = MagicMock()
    stu = _user("student", status="suspended", suspension_reason="Policy violation")

    with pytest.raises(HTTPException) as exc:
        ensure_account_active(db, stu)
    assert exc.value.status_code == 403
    assert "Policy violation" in exc.value.detail

    # Expired suspension automatically reactivates
    stu.suspension_expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
    assert maybe_expire_suspension(db, stu) is True
    assert stu.account_status == "active"
    ensure_account_active(db, stu)  # Should no longer raise

    # Manual suspend & reactivate
    adm = _user("admin")
    suspend_user(db, actor=adm, target=stu, reason="Temporary hold")
    assert stu.account_status == "suspended"
    reactivate_user(db, actor=adm, target=stu)
    assert stu.account_status == "active"


def test_teacher_upload_scoped_to_assigned_courses(monkeypatch):
    tch = _user("teacher")
    db = MagicMock()
    monkeypatch.setattr(
        "app.services.management.permissions.get_teacher_course_ids",
        lambda _db, _tid: {1, 2},
    )
    assert can_upload_to_course(db, tch, 1) is True
    assert can_upload_to_course(db, tch, 99) is False
    assert can_upload_to_course(db, _user("student"), 1) is False
    assert can_upload_to_course(db, _user("admin"), 99) is True
    assert can_upload_to_course(db, _user("super_admin"), 99) is True
