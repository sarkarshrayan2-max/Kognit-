"""Centralized four-role RBAC permission helpers."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.course import (
    Course,
    StudentCourseEnrollment,
    TeacherCourseAssignment,
)
from app.models.user import VALID_ROLES, User

ROLE_RANK: dict[str, int] = {
    "student": 1,
    "teacher": 2,
    "admin": 3,
    "super_admin": 4,
}


def normalize_role(role: str | None) -> str:
    value = (role or "student").strip().lower()
    return value if value in VALID_ROLES else "student"


def is_super_admin(user: User) -> bool:
    return normalize_role(user.role) == "super_admin"


def is_admin_or_above(user: User) -> bool:
    return normalize_role(user.role) in {"admin", "super_admin"}


def is_teacher_or_above(user: User) -> bool:
    return normalize_role(user.role) in {"teacher", "admin", "super_admin"}


def can_manage_role(actor_role: str, target_role: str) -> bool:
    """Return True if actor_role is allowed to create/modify/assign target_role."""
    actor = normalize_role(actor_role)
    target = normalize_role(target_role)
    if actor == "super_admin":
        return target in VALID_ROLES
    if actor == "admin":
        return target in {"teacher", "student"}
    return False


def can_modify_user(actor: User, target: User) -> bool:
    """Admins can never modify super_admins or peer admins."""
    actor_role = normalize_role(actor.role)
    target_role = normalize_role(target.role)
    if actor_role == "super_admin":
        return True
    if actor_role == "admin":
        return target_role in {"teacher", "student"}
    return False


def get_teacher_course_ids(db: Session, teacher_id: uuid.UUID) -> set[int]:
    return set(
        db.scalars(
            select(TeacherCourseAssignment.course_id).where(
                TeacherCourseAssignment.teacher_id == teacher_id
            )
        ).all()
    )


def get_student_course_ids(db: Session, student_id: uuid.UUID) -> set[int]:
    return set(
        db.scalars(
            select(StudentCourseEnrollment.course_id).where(
                StudentCourseEnrollment.student_id == student_id
            )
        ).all()
    )


def can_upload_to_course(db: Session, user: User, course_id: int) -> bool:
    role = normalize_role(user.role)
    if role in {"super_admin", "admin"}:
        return True
    if role == "teacher":
        return course_id in get_teacher_course_ids(db, user.id)
    return False


def can_access_course(db: Session, user: User, course_id: int) -> bool:
    """Check if user can view/chat with a given course."""
    role = normalize_role(user.role)
    if role in {"super_admin", "admin"}:
        return True
    if role == "teacher":
        return course_id in get_teacher_course_ids(db, user.id)
    # Student: enforce enrollment if enabled OR if the student has explicit enrollments
    if settings.enforce_course_enrollment:
        return course_id in get_student_course_ids(db, user.id)
    enrolled = get_student_course_ids(db, user.id)
    if enrolled:
        return course_id in enrolled
    return True


def list_accessible_courses(db: Session, user: User) -> list[Course]:
    role = normalize_role(user.role)
    if role in {"super_admin", "admin"}:
        return list(db.scalars(select(Course).order_by(Course.code)).all())
    if role == "teacher":
        course_ids = get_teacher_course_ids(db, user.id)
        if not course_ids:
            return []
        return list(
            db.scalars(select(Course).where(Course.id.in_(course_ids)).order_by(Course.code)).all()
        )
    # Student
    enrolled = get_student_course_ids(db, user.id)
    if settings.enforce_course_enrollment or enrolled:
        if not enrolled:
            return []
        return list(
            db.scalars(select(Course).where(Course.id.in_(enrolled)).order_by(Course.code)).all()
        )
    return list(db.scalars(select(Course).order_by(Course.code)).all())
