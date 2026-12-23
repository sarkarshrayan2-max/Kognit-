"""Persistent PostgreSQL audit trail + structured logger bridge."""

from __future__ import annotations

import logging
import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.core.logging import audit_log as log_audit_event
from app.core.logging import sanitize_log_value
from app.models.audit_log import AuditLog

logger = logging.getLogger("kognit.audit_service")


def record_audit_event(
    db: Session,
    *,
    action: str,
    actor_user_id: uuid.UUID | None = None,
    actor_role: str | None = None,
    target_user_id: uuid.UUID | None = None,
    target_resource: str | None = None,
    ip_address: str | None = None,
    outcome: str = "success",
    details: dict[str, Any] | None = None,
    commit: bool = True,
) -> AuditLog:
    """Persist an immutable audit log record and mirror it to the structured log."""
    safe_details = None
    if details:
        safe_details = {
            str(k)[:64]: sanitize_log_value(v, max_len=300)
            for k, v in details.items()
            if str(k).lower() not in {"password", "password_hash", "token", "secret", "api_key"}
        }

    entry = AuditLog(
        actor_user_id=actor_user_id,
        actor_role=actor_role,
        action=sanitize_log_value(action, max_len=128),
        target_user_id=target_user_id,
        target_resource=sanitize_log_value(target_resource, max_len=255) if target_resource else None,
        ip_address=sanitize_log_value(ip_address, max_len=64) if ip_address else None,
        outcome=sanitize_log_value(outcome, max_len=32),
        details=safe_details,
    )
    db.add(entry)
    if commit:
        try:
            db.commit()
            db.refresh(entry)
        except Exception:
            db.rollback()
            logger.exception("Failed persisting audit event: %s", action)

    log_audit_event(
        action,
        outcome=outcome,
        user_id=str(actor_user_id) if actor_user_id else None,
        role=actor_role,
        client_ip=ip_address,
        metadata={
            "target_user_id": str(target_user_id) if target_user_id else None,
            "target_resource": target_resource,
            **(safe_details or {}),
        },
    )
    return entry
