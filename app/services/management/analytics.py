"""Real database-backed analytics for Super Admin, Admin, and Teacher dashboards."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.chat import Conversation, Message
from app.models.course import Course, StudentCourseEnrollment
from app.models.usage import UsageRecord
from app.models.user import User
from app.services.management.permissions import get_teacher_course_ids, normalize_role


def get_system_analytics(db: Session, *, actor: User) -> dict:
    role = normalize_role(actor.role)
    now = datetime.now(timezone.utc)
    day_ago = now - timedelta(days=1)
    month_ago = now - timedelta(days=30)

    if role == "teacher":
        course_ids = get_teacher_course_ids(db, actor.id)
        if not course_ids:
            return {
                "scope": "teacher",
                "questions_by_subject": [],
                "unanswered_count": 0,
            }
        q_by_subj = db.execute(
            select(Course.code, func.count(Message.id))
            .join(Conversation, Conversation.course_id == Course.id)
            .join(Message, Message.conversation_id == Conversation.id)
            .where(Message.role == "user", Course.id.in_(course_ids))
            .group_by(Course.code)
        ).all()
        unanswered = int(
            db.scalar(
                select(func.count(Message.id))
                .join(Conversation, Message.conversation_id == Conversation.id)
                .where(
                    Message.is_unanswered.is_(True),
                    Conversation.course_id.in_(course_ids),
                )
            )
            or 0
        )
        return {
            "scope": "teacher",
            "questions_by_subject": [{"course_code": c, "count": int(n)} for c, n in q_by_subj],
            "unanswered_count": unanswered,
        }

    total_users = int(db.scalar(select(func.count(User.id))) or 0)
    active_users = int(
        db.scalar(select(func.count(User.id)).where(User.account_status == "active")) or 0
    )
    suspended_users = int(
        db.scalar(select(func.count(User.id)).where(User.account_status == "suspended")) or 0
    )
    dau = int(
        db.scalar(
            select(func.count(func.distinct(Conversation.user_id)))
            .join(Message, Message.conversation_id == Conversation.id)
            .where(Message.created_at >= day_ago)
        )
        or 0
    )
    mau = int(
        db.scalar(
            select(func.count(func.distinct(Conversation.user_id)))
            .join(Message, Message.conversation_id == Conversation.id)
            .where(Message.created_at >= month_ago)
        )
        or 0
    )

    by_role_rows = db.execute(
        select(User.role, func.count(User.id)).group_by(User.role)
    ).all()

    students_by_subject_rows = db.execute(
        select(Course.code, func.count(StudentCourseEnrollment.id))
        .outerjoin(StudentCourseEnrollment, StudentCourseEnrollment.course_id == Course.id)
        .group_by(Course.code)
        .order_by(Course.code)
    ).all()

    questions_by_subject_rows = db.execute(
        select(Course.code, func.count(Message.id))
        .join(Conversation, Conversation.course_id == Course.id)
        .join(Message, Message.conversation_id == Conversation.id)
        .where(Message.role == "user")
        .group_by(Course.code)
        .order_by(func.count(Message.id).desc())
    ).all()

    unanswered_count = int(
        db.scalar(select(func.count(Message.id)).where(Message.is_unanswered.is_(True))) or 0
    )

    usage_totals = db.execute(
        select(
            func.coalesce(func.sum(UsageRecord.request_count), 0),
            func.coalesce(func.sum(UsageRecord.token_count), 0),
            func.coalesce(func.sum(UsageRecord.estimated_cost_usd), 0.0),
        )
    ).one()

    return {
        "scope": "institution",
        "total_users": total_users,
        "active_users": active_users,
        "suspended_users": suspended_users,
        "daily_active_users": dau,
        "monthly_active_users": mau,
        "users_by_role": {str(r): int(n) for r, n in by_role_rows},
        "students_by_subject": [
            {"course_code": c, "count": int(n)} for c, n in students_by_subject_rows
        ],
        "questions_by_subject": [
            {"course_code": c, "count": int(n)} for c, n in questions_by_subject_rows
        ],
        "unanswered_count": unanswered_count,
        "usage_totals": {
            "requests": int(usage_totals[0]),
            "tokens": int(usage_totals[1]),
            "estimated_cost_usd": round(float(usage_totals[2]), 6),
        },
    }
