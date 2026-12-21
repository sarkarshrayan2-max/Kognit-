from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.api.auth import require_admin


def test_require_admin_allows_admin_user():
    admin = SimpleNamespace(email="admin@example.com", role="admin")
    assert require_admin(current_user=admin) is admin


def test_require_admin_blocks_student_user():
    student = SimpleNamespace(email="student@example.com", role="student")
    with pytest.raises(HTTPException) as exc:
        require_admin(current_user=student)
    assert exc.value.status_code == 403
    assert "Admin privileges required" in exc.value.detail


def test_require_admin_blocks_missing_role():
    user = SimpleNamespace(email="user@example.com", role=None)
    with pytest.raises(HTTPException) as exc:
        require_admin(current_user=user)
    assert exc.value.status_code == 403
