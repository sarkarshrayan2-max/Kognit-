import hmac
import ipaddress
import logging
import secrets
import socket
import time
from typing import Optional
from urllib.parse import urlparse

import redis
import redis.exceptions
from fastapi import HTTPException, Request, Response, status

from app.core.config import settings

logger = logging.getLogger("kognit.security")

STUDENT_COOKIE_NAME = "kognit_access_token"
ADMIN_COOKIE_NAME = "kognit_admin_access_token"
CSRF_COOKIE_NAME = "kognit_csrf_token"
CSRF_HEADER_NAME = "x-csrf-token"

_REVOCATION_PREFIX = "kognit:revoked_jti:"
_STATE_CHANGING_METHODS = {"POST", "PUT", "PATCH", "DELETE"}

_BLOCKED_HOSTS = {
    "localhost",
    "localhost.localdomain",
    "metadata.google.internal",
}

_revocation_redis: Optional[redis.Redis] = None


def _get_redis() -> redis.Redis:
    global _revocation_redis
    if _revocation_redis is None:
        _revocation_redis = redis.Redis(
            host=settings.redis_host,
            port=settings.redis_port,
            password=settings.redis_password or None,
            decode_responses=True,
            socket_connect_timeout=1.5,
            socket_timeout=1.5,
        )
    return _revocation_redis


def revoke_token(jti: str, exp_timestamp: float | int) -> None:
    """Store a revoked JWT ID in Redis until its natural expiration."""
    if not jti:
        return
    ttl = int(float(exp_timestamp) - time.time())
    if ttl <= 0:
        return
    try:
        _get_redis().set(f"{_REVOCATION_PREFIX}{jti}", "1", ex=ttl)
    except redis.exceptions.RedisError as exc:
        logger.warning("Failed to revoke JWT jti in Redis: %s", exc)


def is_token_revoked(jti: str | None) -> bool:
    """Check whether a JWT ID has been explicitly revoked."""
    if not jti:
        return False
    try:
        return bool(_get_redis().exists(f"{_REVOCATION_PREFIX}{jti}"))
    except redis.exceptions.RedisError as exc:
        logger.warning("Redis unavailable during token revocation check: %s", exc)
        # Fail closed in production so revoked tokens cannot bypass logout.
        return settings.is_production


def generate_csrf_token() -> str:
    return secrets.token_urlsafe(32)


def cookie_name_for_scope(scope: str | None) -> str:
    if (scope or "").strip().lower() == "admin":
        return ADMIN_COOKIE_NAME
    return STUDENT_COOKIE_NAME


def set_auth_cookies(
    response: Response,
    access_token: str,
    *,
    scope: str = "student",
    max_age_seconds: Optional[int] = None,
) -> str:
    """Set HttpOnly auth cookie and matching CSRF double-submit cookie."""
    max_age = max_age_seconds or (settings.jwt_access_token_expire_minutes * 60)
    secure = settings.effective_cookie_secure
    samesite = (settings.cookie_samesite or "lax").lower()
    domain = settings.cookie_domain.strip() or None
    auth_cookie = cookie_name_for_scope(scope)

    response.set_cookie(
        key=auth_cookie,
        value=access_token,
        httponly=True,
        secure=secure,
        samesite=samesite,
        max_age=max_age,
        path="/",
        domain=domain,
    )

    csrf_token = generate_csrf_token()
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=csrf_token,
        httponly=False,
        secure=secure,
        samesite=samesite,
        max_age=max_age,
        path="/",
        domain=domain,
    )
    return csrf_token


def clear_auth_cookies(response: Response, scope: str | None = None) -> None:
    """Clear auth cookie(s) and CSRF cookie."""
    domain = settings.cookie_domain.strip() or None
    targets = (
        [cookie_name_for_scope(scope)]
        if scope
        else [STUDENT_COOKIE_NAME, ADMIN_COOKIE_NAME]
    )
    for name in targets:
        response.delete_cookie(key=name, path="/", domain=domain)
    response.delete_cookie(key=CSRF_COOKIE_NAME, path="/", domain=domain)


def verify_origin_header(request: Request) -> None:
    """Validate Origin/Referer against configured trusted origins."""
    allowed = set(settings.allowed_origins_list)
    origin = (request.headers.get("origin") or "").strip().rstrip("/")
    if origin:
        if origin not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cross-origin request rejected.",
            )
        return

    referer = (request.headers.get("referer") or "").strip()
    if referer:
        parsed = urlparse(referer)
        ref_origin = f"{parsed.scheme}://{parsed.netloc}".rstrip("/")
        if ref_origin and ref_origin not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cross-origin request rejected.",
            )


def verify_csrf_for_cookie_auth(request: Request) -> None:
    """Enforce Origin/Referer + double-submit CSRF token on cookie-authed mutations."""
    if not settings.csrf_enabled:
        return
    if request.method.upper() not in _STATE_CHANGING_METHODS:
        return

    verify_origin_header(request)

    csrf_cookie = request.cookies.get(CSRF_COOKIE_NAME, "")
    csrf_header = request.headers.get(CSRF_HEADER_NAME, "")
    if (
        not csrf_cookie
        or not csrf_header
        or not hmac.compare_digest(csrf_cookie, csrf_header)
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Missing or invalid CSRF token.",
        )


def is_safe_http_url(url: str, *, require_https: bool = False) -> bool:
    """Allow only http(s) URLs (or https-only) with a valid host."""
    if not url or not isinstance(url, str):
        return False
    cleaned = url.strip()
    parsed = urlparse(cleaned)
    allowed_schemes = {"https"} if require_https else {"https", "http"}
    if parsed.scheme.lower() not in allowed_schemes:
        return False
    if not parsed.netloc or parsed.username or parsed.password:
        return False
    return True


def is_safe_external_url(url: str, *, require_https: bool = True) -> bool:
    """Validate an external URL against SSRF targets (loopback, private, metadata)."""
    if not is_safe_http_url(url, require_https=require_https):
        return False

    hostname = (urlparse(url).hostname or "").strip().lower().rstrip(".")
    if not hostname or hostname in _BLOCKED_HOSTS:
        return False
    if hostname.endswith(".local") or hostname.endswith(".internal"):
        return False

    def _is_public_ip(raw_ip: str) -> bool:
        try:
            addr = ipaddress.ip_address(raw_ip)
        except ValueError:
            return False
        if (
            addr.is_private
            or addr.is_loopback
            or addr.is_link_local
            or addr.is_multicast
            or addr.is_reserved
            or addr.is_unspecified
        ):
            return False
        return True

    # Direct IP literal check
    try:
        ipaddress.ip_address(hostname)
        return _is_public_ip(hostname)
    except ValueError:
        pass

    # DNS resolution check (guards against internal aliases & simple rebinding)
    try:
        infos = socket.getaddrinfo(hostname, None)
    except socket.gaierror:
        return False

    if not infos:
        return False

    for info in infos:
        sockaddr = info[4]
        if not sockaddr:
            return False
        if not _is_public_ip(sockaddr[0]):
            return False

    return True
