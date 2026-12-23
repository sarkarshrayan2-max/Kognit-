import hashlib
import secrets
import uuid
from datetime import datetime, timedelta, timezone

import bcrypt
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.logging import audit_log
from app.core.rate_limit import (
    check_account_login_limit,
    get_client_ip,
    rate_limit_auth,
)
from app.core.security import (
    ADMIN_COOKIE_NAME,
    CSRF_COOKIE_NAME,
    STUDENT_COOKIE_NAME,
    clear_auth_cookies,
    generate_csrf_token,
    is_token_revoked,
    revoke_token,
    set_auth_cookies,
    verify_csrf_for_cookie_auth,
)
from app.models.user import User
from app.models.user_invitation import UserInvitation
from app.schemas.auth import (
    LoginRequest,
    PasswordResetConfirm,
    PasswordResetRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)
from app.services.management.audit_service import record_audit_event
from app.services.management.mfa import (
    build_otpauth_uri,
    consume_recovery_code,
    decrypt_secret,
    encrypt_secret,
    generate_recovery_codes,
    generate_totp_secret,
    verify_totp_code,
)
from app.services.email.mailer import send_password_reset_email
from app.services.management.permissions import (
    is_admin_or_above,
    is_super_admin,
    is_teacher_or_above,
    normalize_role,
)
from app.services.management.suspension import ensure_account_active

router = APIRouter(
    prefix="/auth",
    tags=["Authentication"],
)

security = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    password_bytes = password.encode("utf-8")

    if len(password_bytes) > 72:
        raise ValueError("Password cannot exceed 72 bytes.")

    return bcrypt.hashpw(
        password_bytes,
        bcrypt.gensalt(),
    ).decode("utf-8")


def verify_password(
    plain_password: str,
    hashed_password: str,
) -> bool:
    password_bytes = plain_password.encode("utf-8")

    if len(password_bytes) > 72:
        return False

    try:
        return bcrypt.checkpw(
            password_bytes,
            hashed_password.encode("utf-8"),
        )
    except ValueError:
        return False


def create_access_token(
    user_id: str,
    *,
    role: str = "student",
    scope: str = "student",
) -> str:
    now = datetime.now(timezone.utc)
    expire = now + timedelta(minutes=settings.jwt_access_token_expire_minutes)

    payload = {
        "sub": user_id,
        "role": (role or "student").lower(),
        "scope": (scope or "student").lower(),
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "iat": int(now.timestamp()),
        "jti": uuid.uuid4().hex,
        "exp": expire,
    }

    return jwt.encode(
        payload,
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )


def _decode_token(token: str) -> dict:
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
            issuer=settings.jwt_issuer,
            audience=settings.jwt_audience,
        )
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token",
        )

    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token",
        )

    jti = payload.get("jti")
    if is_token_revoked(jti):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token has been revoked",
        )

    return payload


def _extract_token(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None,
) -> tuple[str | None, bool]:
    """Return (token, used_cookie). Prefer explicit Authorization header if sent."""
    if credentials and credentials.credentials:
        return credentials.credentials, False

    requested_scope = (request.headers.get("x-kognit-scope") or "").strip().lower()
    if requested_scope == "admin":
        token = request.cookies.get(ADMIN_COOKIE_NAME)
        if token:
            return token, True
        return None, False

    if requested_scope == "student":
        token = request.cookies.get(STUDENT_COOKIE_NAME)
        if token:
            return token, True
        return None, False

    # Default cookie lookup: student cookie first, then admin cookie.
    token = request.cookies.get(STUDENT_COOKIE_NAME) or request.cookies.get(
        ADMIN_COOKIE_NAME
    )
    if token:
        return token, True
    return None, False


def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
    db: Session = Depends(get_db),
) -> User:
    token, used_cookie = _extract_token(request, credentials)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
        )

    if used_cookie:
        verify_csrf_for_cookie_auth(request)

    payload = _decode_token(token)
    user_id = payload.get("sub")

    try:
        parsed_uid = uuid.UUID(str(user_id))
    except (ValueError, TypeError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token",
        )

    user = db.get(User, parsed_uid)

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
        )

    # Always enforce live DB account status (blocks suspended users even with valid JWT)
    ensure_account_active(db, user)

    request.state.token_payload = payload
    request.state.auth_via_cookie = used_cookie
    return user


def require_super_admin(
    current_user: User = Depends(get_current_user),
    request: Request = None,
) -> User:
    if not is_super_admin(current_user):
        audit_log(
            "super_admin.access_denied",
            outcome="denied",
            user_id=str(getattr(current_user, "id", "") or "") or None,
            role=getattr(current_user, "role", None),
            client_ip=get_client_ip(request) if request is not None else None,
            metadata={
                "path": request.url.path if request is not None else None,
                "method": request.method if request is not None else None,
            },
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Super Admin privileges required.",
        )
    return current_user


def require_admin(
    current_user: User = Depends(get_current_user),
    request: Request = None,
) -> User:
    if not is_admin_or_above(current_user):
        audit_log(
            "admin.access_denied",
            outcome="denied",
            user_id=str(getattr(current_user, "id", "") or "") or None,
            role=getattr(current_user, "role", None),
            client_ip=get_client_ip(request) if request is not None else None,
            metadata={
                "path": request.url.path if request is not None else None,
                "method": request.method if request is not None else None,
            },
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required.",
        )

    return current_user


def require_teacher_or_above(
    current_user: User = Depends(get_current_user),
    request: Request = None,
) -> User:
    if not is_teacher_or_above(current_user):
        audit_log(
            "teacher.access_denied",
            outcome="denied",
            user_id=str(getattr(current_user, "id", "") or "") or None,
            role=getattr(current_user, "role", None),
            client_ip=get_client_ip(request) if request is not None else None,
            metadata={
                "path": request.url.path if request is not None else None,
                "method": request.method if request is not None else None,
            },
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Teacher or administrator privileges required.",
        )
    return current_user


@router.get("/csrf")
def get_csrf_token(response: Response):
    token = generate_csrf_token()
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=token,
        httponly=False,
        secure=settings.effective_cookie_secure,
        samesite=(settings.cookie_samesite or "lax").lower(),
        max_age=settings.jwt_access_token_expire_minutes * 60,
        path="/",
        domain=settings.cookie_domain.strip() or None,
    )
    return {"csrf_token": token}


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(
    payload: RegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
    _rate_limit: None = Depends(rate_limit_auth),
):
    normalized_email = payload.email.lower()
    client_ip = get_client_ip(request)

    allowed_domains = settings.allowed_email_domains_list
    if allowed_domains:
        domain = normalized_email.rsplit("@", 1)[-1]
        if domain not in allowed_domains:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Registration is restricted to approved institutional email domains.",
            )

    existing_user = db.scalar(
        select(User).where(User.email == normalized_email)
    )

    if existing_user:
        audit_log(
            "auth.register",
            outcome="conflict",
            client_ip=client_ip,
        )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email is already registered",
        )

    # Controlled registration: never allow client to pick role.
    reg_mode = (settings.registration_mode or "open").strip().lower()
    assigned_role = "student"
    initial_status = "active"
    verified = False
    invitation: UserInvitation | None = None

    if payload.invitation_token:
        tok_hash = hashlib.sha256(payload.invitation_token.encode("utf-8")).hexdigest()
        invitation = db.scalar(
            select(UserInvitation).where(
                UserInvitation.token_hash == tok_hash,
                UserInvitation.email == normalized_email,
                UserInvitation.accepted_at.is_(None),
            )
        )
        now = datetime.now(timezone.utc)
        if not invitation:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid or already used invitation token.",
            )
        exp = invitation.expires_at
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        if exp <= now:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invitation token has expired.",
            )
        assigned_role = normalize_role(invitation.role)
        initial_status = "active"
        verified = True
    elif reg_mode == "invite_only":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Registration requires a valid invitation.",
        )
    elif reg_mode == "approval_required":
        initial_status = "pending_approval"

    user = User(
        email=normalized_email,
        name=payload.name,
        password_hash=hash_password(payload.password),
        role=assigned_role,
        account_status=initial_status,
        email_verified=verified,
    )

    db.add(user)
    if invitation is not None:
        invitation.accepted_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(user)

    record_audit_event(
        db,
        action="auth.register",
        actor_user_id=user.id,
        actor_role=user.role,
        target_user_id=user.id,
        target_resource=f"user:{user.id}",
        ip_address=client_ip,
        outcome="success",
        details={"status": initial_status, "via_invite": invitation is not None},
    )

    return user


@router.post(
    "/login",
    response_model=TokenResponse,
)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    _rate_limit: None = Depends(rate_limit_auth),
):
    normalized_email = payload.email.lower()
    client_ip = get_client_ip(request)
    check_account_login_limit(normalized_email)

    user = db.scalar(
        select(User).where(User.email == normalized_email)
    )

    if not user or not user.password_hash or not verify_password(
        payload.password,
        user.password_hash,
    ):
        audit_log(
            "auth.login",
            outcome="failure",
            client_ip=client_ip,
            metadata={"scope": payload.scope},
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    if payload.scope == "admin" and not is_teacher_or_above(user):
        audit_log(
            "auth.admin_login_denied",
            outcome="denied",
            user_id=str(user.id),
            role=user.role,
            client_ip=client_ip,
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Staff or administrator privileges required.",
        )

    ensure_account_active(db, user)

    if user.mfa_enabled:
        mfa_code = (payload.mfa_code or "").strip()
        if not mfa_code:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="MFA code required.",
            )
        secret = decrypt_secret(user.mfa_secret_encrypted or "")
        totp_ok = bool(secret) and verify_totp_code(secret, mfa_code, user_id=str(user.id))
        recovery_ok = False
        if not totp_ok:
            recovery_ok, remaining = consume_recovery_code(user.mfa_recovery_hashes, mfa_code)
            if recovery_ok:
                user.mfa_recovery_hashes = remaining
        if not totp_ok and not recovery_ok:
            record_audit_event(
                db,
                action="auth.mfa_login_failed",
                actor_user_id=user.id,
                actor_role=user.role,
                target_user_id=user.id,
                ip_address=client_ip,
                outcome="failure",
            )
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid MFA code.",
            )

    user.last_login_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(user)

    access_token = create_access_token(
        str(user.id),
        role=user.role,
        scope=payload.scope,
    )

    csrf_token = set_auth_cookies(
        response,
        access_token,
        scope=payload.scope,
    )

    record_audit_event(
        db,
        action="auth.login",
        actor_user_id=user.id,
        actor_role=user.role,
        target_user_id=user.id,
        ip_address=client_ip,
        outcome="success",
        details={"scope": payload.scope},
    )

    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        csrf_token=csrf_token,
        user=UserResponse.model_validate(user),
    )


@router.post("/password-reset/request")
def request_password_reset(
    payload: PasswordResetRequest,
    request: Request,
    db: Session = Depends(get_db),
    _rate_limit: None = Depends(rate_limit_auth),
):
    normalized_email = payload.email.lower()
    user = db.scalar(select(User).where(User.email == normalized_email))
    if user:
        raw_token = secrets.token_urlsafe(32)
        user.reset_token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
        user.reset_token_expires_at = datetime.now(timezone.utc) + timedelta(
            minutes=settings.password_reset_expire_minutes
        )
        db.commit()
        send_password_reset_email(user.email, raw_token)
        record_audit_event(
            db,
            action="auth.password_reset_requested",
            actor_user_id=user.id,
            actor_role=user.role,
            target_user_id=user.id,
            ip_address=get_client_ip(request),
        )
    # Generic response prevents user enumeration
    return {
        "status": "ok",
        "message": "If the account exists, password reset instructions have been issued.",
    }


@router.post("/password-reset/confirm")
def confirm_password_reset(
    payload: PasswordResetConfirm,
    request: Request,
    db: Session = Depends(get_db),
    _rate_limit: None = Depends(rate_limit_auth),
):
    tok_hash = hashlib.sha256(payload.token.encode("utf-8")).hexdigest()
    user = db.scalar(select(User).where(User.reset_token_hash == tok_hash))
    now = datetime.now(timezone.utc)
    if not user or not user.reset_token_expires_at:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired password reset token.",
        )
    exp = user.reset_token_expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp <= now:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired password reset token.",
        )
    user.password_hash = hash_password(payload.new_password)
    user.reset_token_hash = None
    user.reset_token_expires_at = None
    db.commit()
    record_audit_event(
        db,
        action="auth.password_reset_completed",
        actor_user_id=user.id,
        actor_role=user.role,
        target_user_id=user.id,
        ip_address=get_client_ip(request),
    )
    return {"status": "password_updated"}


@router.post("/logout")
def logout(
    request: Request,
    response: Response,
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
):
    requested_scope = (request.headers.get("x-kognit-scope") or "").strip().lower()
    token, used_cookie = _extract_token(request, credentials)
    user_id = None

    if token:
        if used_cookie:
            verify_csrf_for_cookie_auth(request)
        try:
            payload = jwt.decode(
                token,
                settings.jwt_secret_key,
                algorithms=[settings.jwt_algorithm],
                issuer=settings.jwt_issuer,
                audience=settings.jwt_audience,
                options={"verify_exp": False},
            )
            user_id = payload.get("sub")
            jti = payload.get("jti")
            exp = payload.get("exp")
            if jti and exp:
                revoke_token(jti, exp)
        except JWTError:
            pass

    clear_auth_cookies(response, scope=requested_scope or None)
    audit_log(
        "auth.logout",
        outcome="success",
        user_id=str(user_id) if user_id else None,
        client_ip=get_client_ip(request),
        metadata={"scope": requested_scope or "all"},
    )
    return {"status": "logged_out"}


@router.get(
    "/me",
    response_model=UserResponse,
)
def get_me(
    current_user: User = Depends(get_current_user),
):
    return current_user


class MfaCodeRequest(BaseModel):
    code: str = Field(min_length=6, max_length=32)


@router.get("/mfa/status")
def mfa_status(current_user: User = Depends(get_current_user)):
    return {
        "mfa_enabled": bool(current_user.mfa_enabled),
        "mfa_required": bool(
            settings.effective_admin_mfa_required
            and is_teacher_or_above(current_user)
        ),
        "recovery_codes_remaining": len(current_user.mfa_recovery_hashes or []),
    }


@router.post("/mfa/enroll")
def mfa_enroll(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    secret = generate_totp_secret()
    plain_codes, hashed_codes = generate_recovery_codes()
    current_user.mfa_secret_encrypted = encrypt_secret(secret)
    current_user.mfa_recovery_hashes = hashed_codes
    current_user.mfa_enabled = False
    db.commit()

    record_audit_event(
        db,
        action="auth.mfa_enroll_started",
        actor_user_id=current_user.id,
        actor_role=current_user.role,
        target_user_id=current_user.id,
        ip_address=get_client_ip(request),
    )
    return {
        "secret": secret,
        "otpauth_uri": build_otpauth_uri(secret, current_user.email),
        "recovery_codes": plain_codes,
    }


@router.post("/mfa/verify")
def mfa_verify_enable(
    payload: MfaCodeRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if not current_user.mfa_secret_encrypted:
        raise HTTPException(status_code=400, detail="Start MFA enrollment first.")
    secret = decrypt_secret(current_user.mfa_secret_encrypted)
    if not secret or not verify_totp_code(secret, payload.code, user_id=str(current_user.id)):
        raise HTTPException(status_code=400, detail="Invalid TOTP verification code.")

    current_user.mfa_enabled = True
    db.commit()

    record_audit_event(
        db,
        action="auth.mfa_enabled",
        actor_user_id=current_user.id,
        actor_role=current_user.role,
        target_user_id=current_user.id,
        ip_address=get_client_ip(request),
    )
    return {"status": "mfa_enabled"}


@router.post("/mfa/disable")
def mfa_disable(
    payload: MfaCodeRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if not current_user.mfa_enabled:
        return {"status": "mfa_already_disabled"}
    secret = decrypt_secret(current_user.mfa_secret_encrypted or "")
    totp_ok = bool(secret) and verify_totp_code(secret, payload.code, user_id=str(current_user.id))
    recovery_ok, _ = consume_recovery_code(current_user.mfa_recovery_hashes, payload.code)
    if not totp_ok and not recovery_ok:
        raise HTTPException(status_code=400, detail="Invalid MFA or recovery code.")

    current_user.mfa_enabled = False
    current_user.mfa_secret_encrypted = None
    current_user.mfa_recovery_hashes = None
    db.commit()

    record_audit_event(
        db,
        action="auth.mfa_disabled",
        actor_user_id=current_user.id,
        actor_role=current_user.role,
        target_user_id=current_user.id,
        ip_address=get_client_ip(request),
    )
    return {"status": "mfa_disabled"}
