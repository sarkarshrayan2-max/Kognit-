import json
import logging
import re
from datetime import datetime, timezone
from typing import Any

audit_logger = logging.getLogger("kognit.audit")

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]")
_SENSITIVE_KEYS = {
    "password",
    "password_hash",
    "token",
    "access_token",
    "secret",
    "api_key",
    "authorization",
    "cookie",
    "csrf_token",
}


def sanitize_log_value(value: Any, max_len: int = 200) -> str:
    """Strip control characters to prevent log injection and cap length."""
    text = str(value if value is not None else "")
    cleaned = _CONTROL_CHARS_RE.sub(" ", text).strip()
    return cleaned[:max_len]


def _redact_mapping(data: dict[str, Any]) -> dict[str, Any]:
    redacted: dict[str, Any] = {}
    for key, val in data.items():
        if key.lower() in _SENSITIVE_KEYS:
            redacted[key] = "[REDACTED]"
        else:
            redacted[key] = sanitize_log_value(val, max_len=256)
    return redacted


def audit_log(
    event: str,
    *,
    outcome: str = "success",
    user_id: str | None = None,
    role: str | None = None,
    client_ip: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> None:
    """Emit a structured, sanitized security audit event without sensitive data."""
    payload: dict[str, Any] = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "event": sanitize_log_value(event, max_len=64),
        "outcome": sanitize_log_value(outcome, max_len=32),
    }
    if user_id:
        payload["user_id"] = sanitize_log_value(user_id, max_len=64)
    if role:
        payload["role"] = sanitize_log_value(role, max_len=32)
    if client_ip:
        payload["client_ip"] = sanitize_log_value(client_ip, max_len=64)
    if metadata:
        payload["metadata"] = _redact_mapping(metadata)

    audit_logger.info("AUDIT %s", json.dumps(payload, ensure_ascii=True))
