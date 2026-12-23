import uuid
from datetime import datetime, timedelta, timezone

import bcrypt
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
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
from app.schemas.auth import (
    LoginRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)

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

    request.state.token_payload = payload
    request.state.auth_via_cookie = used_cookie
    return user


def require_admin(
    current_user: User = Depends(get_current_user),
    request: Request = None,
) -> User:
    if (current_user.role or "student").lower() != "admin":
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

    user = User(
        email=normalized_email,
        name=payload.name,
        password_hash=hash_password(payload.password),
        role="student",
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    audit_log(
        "auth.register",
        outcome="success",
        user_id=str(user.id),
        role=user.role,
        client_ip=client_ip,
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

    if payload.scope == "admin" and (user.role or "student").lower() != "admin":
        audit_log(
            "auth.admin_login_denied",
            outcome="denied",
            user_id=str(user.id),
            role=user.role,
            client_ip=client_ip,
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required.",
        )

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

    audit_log(
        "auth.login",
        outcome="success",
        user_id=str(user.id),
        role=user.role,
        client_ip=client_ip,
        metadata={"scope": payload.scope},
    )

    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        csrf_token=csrf_token,
        user=UserResponse.model_validate(user),
    )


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
