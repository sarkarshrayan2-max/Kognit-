"""Attendance percentage calculation and configurable institutional policy engine."""

from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.attendance import AttendanceRecord
from app.models.usage import AttendancePolicyConfig


def get_attendance_policy(db: Session) -> AttendancePolicyConfig:
    cfg = db.get(AttendancePolicyConfig, 1)
    if cfg is not None:
        return cfg
    return AttendancePolicyConfig(
        id=1,
        normal_threshold=settings.default_attendance_normal_threshold,
        reduced_threshold=settings.default_attendance_reduced_threshold,
        reduced_quota_ratio=settings.default_attendance_reduced_ratio,
        below_threshold_action=settings.default_attendance_below_action,
    )


def calculate_attendance_stats(
    db: Session,
    student_id: uuid.UUID,
    *,
    course_id: int | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
) -> dict:
    stmt = select(AttendanceRecord).where(AttendanceRecord.student_id == student_id)
    if course_id is not None:
        stmt = stmt.where(AttendanceRecord.course_id == course_id)
    if start_date is not None:
        stmt = stmt.where(AttendanceRecord.attendance_date >= start_date)
    if end_date is not None:
        stmt = stmt.where(AttendanceRecord.attendance_date <= end_date)

    rows = list(db.scalars(stmt).all())
    total = len(rows)
    if total == 0:
        return {
            "total_records": 0,
            "present": 0,
            "late": 0,
            "excused": 0,
            "absent": 0,
            "percentage": None,
        }

    present = sum(1 for r in rows if r.status == "present")
    late = sum(1 for r in rows if r.status == "late")
    excused = sum(1 for r in rows if r.status == "excused")
    absent = sum(1 for r in rows if r.status == "absent")
    counted_present = present + late + excused
    percentage = round((counted_present / total) * 100.0, 2)

    return {
        "total_records": total,
        "present": present,
        "late": late,
        "excused": excused,
        "absent": absent,
        "percentage": percentage,
    }


def evaluate_student_attendance_policy(
    db: Session,
    student_id: uuid.UUID,
    *,
    course_id: int | None = None,
) -> dict:
    """Evaluate attendance against configurable policy. Never permanently blocks."""
    stats = calculate_attendance_stats(db, student_id, course_id=course_id)
    pct = stats["percentage"]
    policy = get_attendance_policy(db)

    if pct is None:
        return {
            **stats,
            "policy_action": "normal",
            "quota_multiplier": 1.0,
            "normal_threshold": policy.normal_threshold,
            "reduced_threshold": policy.reduced_threshold,
        }

    if pct >= policy.normal_threshold:
        action = "normal"
        multiplier = 1.0
    elif pct >= policy.reduced_threshold:
        action = "reduced_quota"
        multiplier = max(0.1, min(1.0, float(policy.reduced_quota_ratio)))
    else:
        action = policy.below_threshold_action or "manual_review"
        multiplier = max(0.1, min(1.0, float(policy.reduced_quota_ratio)))

    return {
        **stats,
        "policy_action": action,
        "quota_multiplier": multiplier,
        "normal_threshold": policy.normal_threshold,
        "reduced_threshold": policy.reduced_threshold,
    }
