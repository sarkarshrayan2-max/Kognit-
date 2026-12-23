"""Privacy-aware student activity tracking with retention limits."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.chat import Conversation, Message
from app.models.course import Course
from app.models.user import User
from app.services.management.audit_service import record_audit_event
from app.services.management.permissions import get_teacher_course_ids, normalize_role


def get_recent_activity(
    db: Session,
    *,
    actor: User,
    student_id: uuid.UUID | None = None,
    course_code: str | None = None,
    days: int | None = None,
    limit: int = 50,
    ip_address: str | None = None,
) -> list[dict]:
    retention_days = min(
        int(days or settings.activity_retention_days),
        settings.activity_retention_days,
    )
    cutoff = datetime.now(timezone.utc) - timedelta(days=max(1, retention_days))
    limit = max(1, min(limit, 200))

    stmt = (
        select(Message, Conversation, User, Course)
        .join(Conversation, Message.conversation_id == Conversation.id)
        .join(User, Conversation.user_id == User.id)
        .outerjoin(Course, Conversation.course_id == Course.id)
        .where(
            Message.role == "user",
            Message.created_at >= cutoff,
        )
        .order_by(Message.created_at.desc())
    )

    role = normalize_role(actor.role)
    if role == "teacher":
        assigned_ids = get_teacher_course_ids(db, actor.id)
        if not assigned_ids:
            return []
        stmt = stmt.where(Conversation.course_id.in_(assigned_ids))
    elif role == "student":
        stmt = stmt.where(Conversation.user_id == actor.id)

    if student_id is not None:
        stmt = stmt.where(Conversation.user_id == student_id)
    if course_code and course_code.strip():
        stmt = stmt.where(Course.code == course_code.strip().upper())

    rows = db.execute(stmt.limit(limit)).all()

    record_audit_event(
        db,
        action="activity.view",
        actor_user_id=actor.id,
        actor_role=actor.role,
        target_user_id=student_id,
        target_resource=f"activity:{course_code or 'all'}",
        ip_address=ip_address,
        details={"rows_returned": len(rows), "retention_days": retention_days},
    )

    return [
        {
            "message_id": msg.id,
            "session_id": conv.session_id,
            "user_id": str(user.id),
            "user_email": user.email,
            "user_name": user.name,
            "course_code": course.code if course else None,
            "question": msg.content[:500],
            "is_unanswered": bool(msg.is_unanswered),
            "created_at": msg.created_at.isoformat() if msg.created_at else None,
        }
        for msg, conv, user, course in rows
    ]
