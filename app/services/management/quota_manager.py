"""Per-role and per-user quota resolution, attendance adjustment, and usage tracking."""

from __future__ import annotations

import uuid
from datetime import date

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.rate_limit import RateLimitResult, _raise_for_result, rate_limiter
from app.models.usage import RoleQuotaConfig, UsageRecord
from app.models.user import User
from app.services.management.attendance_policy import evaluate_student_attendance_policy
from app.services.management.permissions import normalize_role


def get_role_quota(db: Session, role: str) -> tuple[int, int]:
    norm = normalize_role(role)
    cfg = db.get(RoleQuotaConfig, norm)
    if cfg:
        return int(cfg.per_minute_limit), int(cfg.per_day_limit)
    defaults = {
        "super_admin": (settings.quota_super_admin_per_minute, settings.quota_super_admin_per_day),
        "admin": (settings.quota_admin_per_minute, settings.quota_admin_per_day),
        "teacher": (settings.quota_teacher_per_minute, settings.quota_teacher_per_day),
        "student": (settings.quota_student_per_minute, settings.quota_student_per_day),
    }
    return defaults.get(norm, (settings.rate_limit_chat_per_minute, settings.rate_limit_chat_per_day))


def resolve_effective_quota(db: Session, user: User) -> dict:
    role_min, role_day = get_role_quota(db, user.role)
    per_min = user.quota_per_minute if user.quota_per_minute is not None else role_min
    per_day = user.quota_per_day if user.quota_per_day is not None else role_day

    policy_status = "normal"
    attendance_pct = None
    if normalize_role(user.role) == "student":
        eval_result = evaluate_student_attendance_policy(db, user.id)
        attendance_pct = eval_result["percentage"]
        policy_status = eval_result["policy_action"]
        if eval_result["quota_multiplier"] < 1.0:
            per_day = max(1, int(per_day * eval_result["quota_multiplier"]))
            per_min = max(1, int(per_min * eval_result["quota_multiplier"]))

    return {
        "per_minute_limit": int(per_min),
        "per_day_limit": int(per_day),
        "source": "user_override" if (user.quota_per_minute is not None or user.quota_per_day is not None) else "role_default",
        "attendance_percentage": attendance_pct,
        "attendance_policy_action": policy_status,
    }


def enforce_user_chat_quota(db: Session, user: User) -> RateLimitResult:
    quota = resolve_effective_quota(db, user)
    uid = str(user.id)

    min_result = rate_limiter.check(
        key=f"kognit:rl:chat:min:{uid}",
        limit=quota["per_minute_limit"],
        window_seconds=60,
    )
    if not min_result.allowed:
        _raise_for_result(
            min_result,
            f"Rate limit reached — please wait {min_result.retry_after} seconds and try again.",
        )

    day_result = rate_limiter.check(
        key=f"kognit:rl:chat:day:{uid}",
        limit=quota["per_day_limit"],
        window_seconds=86400,
    )
    if not day_result.allowed:
        _raise_for_result(
            day_result,
            "Daily chat quota reached for your account. Please try again tomorrow.",
        )

    return min_result


def record_chat_usage(
    db: Session,
    *,
    user_id: uuid.UUID,
    course_code: str,
    tokens: int = 0,
) -> UsageRecord:
    today = date.today()
    norm_course = (course_code or "GENERAL").strip().upper()[:50]
    safe_tokens = max(0, int(tokens))
    cost = (safe_tokens / 1000.0) * settings.estimated_cost_per_1k_tokens_usd

    record = db.scalar(
        select(UsageRecord).where(
            UsageRecord.user_id == user_id,
            UsageRecord.usage_date == today,
            UsageRecord.course_code == norm_course,
        )
    )
    if record is None:
        record = UsageRecord(
            user_id=user_id,
            usage_date=today,
            course_code=norm_course,
            request_count=1,
            token_count=safe_tokens,
            estimated_cost_usd=cost,
        )
        db.add(record)
    else:
        record.request_count += 1
        record.token_count += safe_tokens
        record.estimated_cost_usd += cost

    db.commit()
    db.refresh(record)
    return record
