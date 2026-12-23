import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException
from jose import jwt
from pydantic import ValidationError
from starlette.requests import Request
from starlette.responses import Response

from app.api.auth import (
    _decode_token,
    create_access_token,
    hash_password,
    require_admin,
    verify_password,
)
from app.core.config import Settings, settings
from app.core.security import (
    ADMIN_COOKIE_NAME,
    CSRF_COOKIE_NAME,
    STUDENT_COOKIE_NAME,
    set_auth_cookies,
    verify_csrf_for_cookie_auth,
)
from app.models.user import User
from app.schemas.auth import RegisterRequest


def _make_request(
    method: str = "POST",
    path: str = "/chat/stream",
    headers: dict | None = None,
    cookies: dict | None = None,
) -> Request:
    raw_headers = [
        (k.lower().encode("latin-1"), v.encode("latin-1"))
        for k, v in (headers or {}).items()
    ]
    if cookies:
        cookie_str = "; ".join(f"{k}={v}" for k, v in cookies.items())
        raw_headers.append((b"cookie", cookie_str.encode("latin-1")))
    scope = {
        "type": "http",
        "method": method,
        "path": path,
        "headers": raw_headers,
        "client": ("127.0.0.1", 12345),
    }
    return Request(scope)


def test_jwt_contains_required_claims_and_verifies(monkeypatch):
    monkeypatch.setattr("app.api.auth.is_token_revoked", lambda _jti: False)
    uid = str(uuid.uuid4())
    token = create_access_token(uid, role="student", scope="student")
    payload = _decode_token(token)
    assert payload["sub"] == uid
    assert payload["role"] == "student"
    assert payload["scope"] == "student"
    assert payload["iss"] == settings.jwt_issuer
    assert payload["aud"] == settings.jwt_audience
    assert "iat" in payload and "jti" in payload and "exp" in payload


def test_jwt_rejects_expired_wrong_issuer_and_revoked(monkeypatch):
    monkeypatch.setattr("app.api.auth.is_token_revoked", lambda _jti: False)
    now = datetime.now(timezone.utc)

    expired = jwt.encode(
        {
            "sub": str(uuid.uuid4()),
            "iss": settings.jwt_issuer,
            "aud": settings.jwt_audience,
            "exp": now - timedelta(minutes=5),
        },
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )
    with pytest.raises(HTTPException) as exc_exp:
        _decode_token(expired)
    assert exc_exp.value.status_code == 401

    wrong_iss = jwt.encode(
        {
            "sub": str(uuid.uuid4()),
            "iss": "evil-issuer",
            "aud": settings.jwt_audience,
            "exp": now + timedelta(minutes=5),
        },
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )
    with pytest.raises(HTTPException) as exc_iss:
        _decode_token(wrong_iss)
    assert exc_iss.value.status_code == 401

    valid = create_access_token(str(uuid.uuid4()))
    monkeypatch.setattr("app.api.auth.is_token_revoked", lambda _jti: True)
    with pytest.raises(HTTPException) as exc_rev:
        _decode_token(valid)
    assert exc_rev.value.status_code == 401


def test_auth_cookies_set_httponly_and_csrf():
    resp = Response()
    csrf = set_auth_cookies(resp, "tok123", scope="student")
    set_cookies = [v.decode("latin-1") for k, v in resp.raw_headers if k == b"set-cookie"]
    auth_cookie = next(c for c in set_cookies if c.startswith(f"{STUDENT_COOKIE_NAME}="))
    csrf_cookie = next(c for c in set_cookies if c.startswith(f"{CSRF_COOKIE_NAME}="))
    assert "HttpOnly" in auth_cookie
    assert "SameSite=lax" in auth_cookie
    assert csrf in csrf_cookie
    assert "HttpOnly" not in csrf_cookie

    admin_resp = Response()
    set_auth_cookies(admin_resp, "admintok", scope="admin")
    admin_cookies = [v.decode("latin-1") for k, v in admin_resp.raw_headers if k == b"set-cookie"]
    assert any(c.startswith(f"{ADMIN_COOKIE_NAME}=") and "HttpOnly" in c for c in admin_cookies)


def test_csrf_rejects_missing_mismatched_and_bad_origin():
    # Missing CSRF header
    req_missing = _make_request(
        method="POST",
        headers={"origin": "http://localhost:5500"},
        cookies={CSRF_COOKIE_NAME: "abc"},
    )
    with pytest.raises(HTTPException) as exc:
        verify_csrf_for_cookie_auth(req_missing)
    assert exc.value.status_code == 403

    # Mismatched CSRF token
    req_bad_tok = _make_request(
        method="POST",
        headers={"origin": "http://localhost:5500", "x-csrf-token": "wrong"},
        cookies={CSRF_COOKIE_NAME: "abc"},
    )
    with pytest.raises(HTTPException) as exc:
        verify_csrf_for_cookie_auth(req_bad_tok)
    assert exc.value.status_code == 403

    # Disallowed Origin
    req_bad_origin = _make_request(
        method="POST",
        headers={"origin": "https://evil.example.com", "x-csrf-token": "abc"},
        cookies={CSRF_COOKIE_NAME: "abc"},
    )
    with pytest.raises(HTTPException) as exc:
        verify_csrf_for_cookie_auth(req_bad_origin)
    assert exc.value.status_code == 403

    # Valid same-origin + matching CSRF token passes
    req_ok = _make_request(
        method="POST",
        headers={"origin": "http://localhost:5500", "x-csrf-token": "abc"},
        cookies={CSRF_COOKIE_NAME: "abc"},
    )
    verify_csrf_for_cookie_auth(req_ok)

    # GET does not require CSRF
    verify_csrf_for_cookie_auth(_make_request(method="GET"))


def test_password_policy_and_bcrypt_roundtrip():
    with pytest.raises(ValidationError):
        RegisterRequest(email="a@example.com", password="short")
    with pytest.raises(ValidationError):
        RegisterRequest(email="a@example.com", password="onlyletterslong")
    with pytest.raises(ValidationError):
        RegisterRequest(email="a@example.com", password="a1" * 40)  # > 72 bytes

    ok = RegisterRequest(email="a@example.com", password="StrongPassword123")
    hashed = hash_password(ok.password)
    assert hashed != ok.password
    assert verify_password(ok.password, hashed)
    assert not verify_password("WrongPassword123", hashed)


def test_require_admin_enforces_role():
    req = _make_request(method="POST", path="/documents/upload")
    student = User(id=uuid.uuid4(), email="s@example.com", role="student")
    admin = User(id=uuid.uuid4(), email="a@example.com", role="admin")

    with pytest.raises(HTTPException) as exc:
        require_admin(student, req)
    assert exc.value.status_code == 403
    assert require_admin(admin, req) is admin


def test_production_startup_validation_fails_closed():
    bad_jwt = Settings(
        environment="production",
        jwt_secret_key="CHANGE_THIS_IN_PRODUCTION",
        postgres_password="VeryStrongDbPassword123!",
    )
    with pytest.raises(RuntimeError, match="JWT_SECRET_KEY"):
        bad_jwt.validate_startup_settings()

    bad_db = Settings(
        environment="production",
        jwt_secret_key="a" * 40,
        postgres_password="kognit_password",
    )
    with pytest.raises(RuntimeError, match="POSTGRES_PASSWORD"):
        bad_db.validate_startup_settings()

    bad_cors = Settings(
        environment="production",
        jwt_secret_key="a" * 40,
        postgres_password="VeryStrongDbPassword123!",
        cors_origins="*",
    )
    with pytest.raises(RuntimeError, match="CORS_ORIGINS"):
        bad_cors.validate_startup_settings()

    good = Settings(
        environment="production",
        jwt_secret_key="a" * 40,
        postgres_password="VeryStrongDbPassword123!",
        cors_origins="https://kognit.example.com",
    )
    good.validate_startup_settings()
