"""RFC 6238 TOTP MFA service with Fernet encryption, hashed recovery codes, and replay prevention."""

from __future__ import annotations

import base64
import hashlib
import hmac
import logging
import secrets
import struct
import time
from typing import Optional
from urllib.parse import quote

import redis.exceptions
from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings
from app.core.security import _get_redis

logger = logging.getLogger("kognit.mfa")

TOTP_PERIOD_SECONDS = 30
TOTP_DIGITS = 6
_REPLAY_PREFIX = "kognit:mfa_used:"


def _derive_fernet() -> Fernet:
    raw_key = (settings.mfa_encryption_key or "").strip()
    if raw_key:
        try:
            return Fernet(raw_key.encode("utf-8"))
        except Exception:
            digest = hashlib.sha256(raw_key.encode("utf-8")).digest()
            return Fernet(base64.urlsafe_b64encode(digest))
    # Derive deterministically from JWT_SECRET_KEY if MFA_ENCRYPTION_KEY is unset
    digest = hashlib.sha256(f"kognit-mfa:{settings.jwt_secret_key}".encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def generate_totp_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def encrypt_secret(secret: str) -> str:
    return _derive_fernet().encrypt(secret.encode("utf-8")).decode("utf-8")


def decrypt_secret(encrypted: str) -> Optional[str]:
    try:
        return _derive_fernet().decrypt(encrypted.encode("utf-8")).decode("utf-8")
    except (InvalidToken, ValueError):
        return None


def _b32_decode(secret: str) -> bytes:
    padded = secret.strip().upper().replace(" ", "")
    padding = (-len(padded)) % 8
    return base64.b32decode(padded + ("=" * padding), casefold=True)


def compute_totp(secret: str, for_time: Optional[float] = None) -> str:
    ts = time.time() if for_time is None else for_time
    counter = int(ts // TOTP_PERIOD_SECONDS)
    key = _b32_decode(secret)
    msg = struct.pack(">Q", counter)
    digest = hmac.new(key, msg, hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code_int = (struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF) % (10**TOTP_DIGITS)
    return str(code_int).zfill(TOTP_DIGITS)


def verify_totp_code(
    secret: str,
    code: str,
    *,
    user_id: str | None = None,
    window: int = 1,
    now_ts: Optional[float] = None,
) -> bool:
    cleaned = (code or "").strip().replace(" ", "")
    if not cleaned.isdigit() or len(cleaned) != TOTP_DIGITS:
        return False

    ts = time.time() if now_ts is None else now_ts
    current_step = int(ts // TOTP_PERIOD_SECONDS)

    for offset in range(-window, window + 1):
        step = current_step + offset
        expected = compute_totp(secret, for_time=step * TOTP_PERIOD_SECONDS)
        if hmac.compare_digest(expected, cleaned):
            if user_id:
                replay_key = f"{_REPLAY_PREFIX}{user_id}:{step}"
                try:
                    # SET NX prevents replay of the same TOTP step
                    claimed = _get_redis().set(replay_key, "1", nx=True, ex=TOTP_PERIOD_SECONDS * 3)
                    if not claimed:
                        return False
                except redis.exceptions.RedisError:
                    if settings.is_production:
                        return False
            return True
    return False


def build_otpauth_uri(secret: str, email: str, issuer: str = "KOGNIT") -> str:
    label = quote(f"{issuer}:{email}")
    return f"otpauth://totp/{label}?secret={secret}&issuer={quote(issuer)}&digits={TOTP_DIGITS}&period={TOTP_PERIOD_SECONDS}"


def generate_recovery_codes(count: int = 8) -> tuple[list[str], list[str]]:
    """Return (plaintext_codes_to_show_once, sha256_hashed_codes_to_store)."""
    plain = [secrets.token_hex(4).upper() for _ in range(count)]
    hashed = [hash_recovery_code(c) for c in plain]
    return plain, hashed


def hash_recovery_code(code: str) -> str:
    normalized = (code or "").strip().upper().replace("-", "")
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def consume_recovery_code(stored_hashes: list[str] | None, candidate: str) -> tuple[bool, list[str]]:
    if not stored_hashes or not candidate:
        return False, list(stored_hashes or [])
    target_hash = hash_recovery_code(candidate)
    remaining = list(stored_hashes)
    for idx, item in enumerate(remaining):
        if hmac.compare_digest(item, target_hash):
            remaining.pop(idx)
            return True, remaining
    return False, remaining
