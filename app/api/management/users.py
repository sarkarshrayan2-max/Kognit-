import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.auth import hash_password, require_admin
from app.core.config import settings
from app.core.database import get_db
from app.core.rate_limit import check_admin_rate_limit, get_client_ip
from app.models.course import (
    Course,
    StudentCourseEnrollment,
    TeacherCourseAssignment,
)
from app.models.usage import UsageRecord
from app.models.user import User
from app.models.user_invitation import UserInvitation
from app.services.management.attendance_policy import evaluate_student_attendance_policy
from app.services.management.audit_service import record_audit_event
from app.services.email.mailer import send_invitation_email
from app.services.management.permissions import can_manage_role, can_modify_user
from app.services.management.quota_manager import resolve_effective_quota
from app.services.management.user_management import (
    create_user,
    deactivate_user,
    get_user_or_404,
    list_users,
    serialize_user,
)

router = APIRouter(prefix="/users")


class CreateUserRequest(BaseModel):
    email: EmailStr
    name: str | None = Field(default=None, max_length=255)
    password: str = Field(min_length=8, max_length=72)
    role: str = Field(default="student", pattern="^(super_admin|admin|teacher|student)$")


class UpdateUserRequest(BaseModel):
    name: str | None = Field(default=None, max_length=255)
    email_verified: bool | None = None


class CourseAssignmentRequest(BaseModel):
    course_code: str = Field(min_length=1, max_length=50)


class CreateInvitationRequest(BaseModel):
    email: EmailStr
    role: str = Field(default="student", pattern="^(super_admin|admin|teacher|student)$")


@router.get("")
def get_users(
    search: str | None = Query(default=None, max_length=120),
    role: str | None = Query(default=None, max_length=32),
    account_status: str | None = Query(default=None, max_length=32),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    check_admin_rate_limit(str(current_admin.id))
    return list_users(
        db,
        search=search,
        role=role,
        account_status=account_status,
        page=page,
        page_size=page_size,
    )


@router.post("", status_code=status.HTTP_201_CREATED)
def post_user(
    payload: CreateUserRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    check_admin_rate_limit(str(current_admin.id))
    user = create_user(
        db,
        actor=current_admin,
        email=payload.email,
        name=payload.name,
        password_hash=hash_password(payload.password),
        role=payload.role,
        ip_address=get_client_ip(request),
    )
    return serialize_user(user)


@router.post("/invitations", status_code=status.HTTP_201_CREATED)
def create_invitation(
    payload: CreateInvitationRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    check_admin_rate_limit(str(current_admin.id))
    if not can_manage_role(current_admin.role, payload.role):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Role '{current_admin.role}' cannot invite '{payload.role}' users.",
        )

    raw_token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
    expires_at = datetime.now(timezone.utc) + timedelta(hours=settings.invitation_expire_hours)

    inv = UserInvitation(
        email=payload.email.lower(),
        role=payload.role,
        token_hash=token_hash,
        invited_by=current_admin.id,
        expires_at=expires_at,
    )
    db.add(inv)
    db.commit()
    db.refresh(inv)
    email_sent = send_invitation_email(inv.email, inv.role, raw_token)

    record_audit_event(
        db,
        action="user.invite",
        actor_user_id=current_admin.id,
        actor_role=current_admin.role,
        target_resource=f"invitation:{inv.id}",
        ip_address=get_client_ip(request),
        details={"email": inv.email, "role": inv.role},
    )
    return {
        "id": str(inv.id),
        "email": inv.email,
        "role": inv.role,
        "expires_at": inv.expires_at.isoformat(),
        "invitation_token": raw_token,
        "email_sent": email_sent,
    }


@router.get("/{user_id}")
def get_user_detail(
    user_id: str,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    check_admin_rate_limit(str(current_admin.id))
    user = get_user_or_404(db, user_id)

    teacher_courses = [
        c.code
        for c in db.scalars(
            select(Course)
            .join(TeacherCourseAssignment, TeacherCourseAssignment.course_id == Course.id)
            .where(TeacherCourseAssignment.teacher_id == user.id)
        ).all()
    ]
    student_courses = [
        c.code
        for c in db.scalars(
            select(Course)
            .join(StudentCourseEnrollment, StudentCourseEnrollment.course_id == Course.id)
            .where(StudentCourseEnrollment.student_id == user.id)
        ).all()
    ]
    usage_rows = list(
        db.scalars(
            select(UsageRecord)
            .where(UsageRecord.user_id == user.id)
            .order_by(UsageRecord.usage_date.desc())
            .limit(30)
        ).all()
    )

    return {
        **serialize_user(user),
        "assigned_courses": teacher_courses,
        "enrolled_courses": student_courses,
        "effective_quota": resolve_effective_quota(db, user),
        "attendance": evaluate_student_attendance_policy(db, user.id),
        "recent_usage": [
            {
                "date": r.usage_date.isoformat(),
                "course_code": r.course_code,
                "request_count": r.request_count,
                "token_count": r.token_count,
                "estimated_cost_usd": round(float(r.estimated_cost_usd), 6),
            }
            for r in usage_rows
        ],
    }


@router.patch("/{user_id}")
def update_user(
    user_id: str,
    payload: UpdateUserRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    check_admin_rate_limit(str(current_admin.id))
    target = get_user_or_404(db, user_id)
    if not can_modify_user(current_admin, target):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to update this user.",
        )

    if payload.name is not None:
        target.name = payload.name.strip() or None
    if payload.email_verified is not None:
        target.email_verified = payload.email_verified

    db.commit()
    db.refresh(target)

    record_audit_event(
        db,
        action="user.update",
        actor_user_id=current_admin.id,
        actor_role=current_admin.role,
        target_user_id=target.id,
        target_resource=f"user:{target.id}",
        ip_address=get_client_ip(request),
    )
    return serialize_user(target)


@router.delete("/{user_id}")
def delete_or_deactivate_user(
    user_id: str,
    request: Request,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    check_admin_rate_limit(str(current_admin.id))
    target = get_user_or_404(db, user_id)
    updated = deactivate_user(
        db,
        actor=current_admin,
        target=target,
        ip_address=get_client_ip(request),
    )
    return serialize_user(updated)


@router.post("/{user_id}/courses")
def assign_course_to_user(
    user_id: str,
    payload: CourseAssignmentRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    check_admin_rate_limit(str(current_admin.id))
    target = get_user_or_404(db, user_id)
    course = db.scalar(
        select(Course).where(Course.code == payload.course_code.strip().upper())
    )
    if course is None:
        raise HTTPException(status_code=404, detail="Course not found.")

    if target.role == "teacher":
        existing = db.scalar(
            select(TeacherCourseAssignment).where(
                TeacherCourseAssignment.teacher_id == target.id,
                TeacherCourseAssignment.course_id == course.id,
            )
        )
        if existing is None:
            db.add(
                TeacherCourseAssignment(
                    teacher_id=target.id,
                    course_id=course.id,
                    assigned_by=current_admin.id,
                )
            )
            db.commit()
    else:
        existing = db.scalar(
            select(StudentCourseEnrollment).where(
                StudentCourseEnrollment.student_id == target.id,
                StudentCourseEnrollment.course_id == course.id,
            )
        )
        if existing is None:
            db.add(
                StudentCourseEnrollment(
                    student_id=target.id,
                    course_id=course.id,
                    enrolled_by=current_admin.id,
                )
            )
            db.commit()

    record_audit_event(
        db,
        action="user.course_assign",
        actor_user_id=current_admin.id,
        actor_role=current_admin.role,
        target_user_id=target.id,
        target_resource=f"course:{course.code}",
        ip_address=get_client_ip(request),
        details={"target_role": target.role, "course_code": course.code},
    )
    return {"status": "assigned", "user_id": str(target.id), "course_code": course.code}


@router.delete("/{user_id}/courses/{course_code}")
def remove_course_from_user(
    user_id: str,
    course_code: str,
    request: Request,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    check_admin_rate_limit(str(current_admin.id))
    target = get_user_or_404(db, user_id)
    course = db.scalar(select(Course).where(Course.code == course_code.strip().upper()))
    if course is None:
        raise HTTPException(status_code=404, detail="Course not found.")

    if target.role == "teacher":
        row = db.scalar(
            select(TeacherCourseAssignment).where(
                TeacherCourseAssignment.teacher_id == target.id,
                TeacherCourseAssignment.course_id == course.id,
            )
        )
        if row:
            db.delete(row)
            db.commit()
    else:
        row = db.scalar(
            select(StudentCourseEnrollment).where(
                StudentCourseEnrollment.student_id == target.id,
                StudentCourseEnrollment.course_id == course.id,
            )
        )
        if row:
            db.delete(row)
            db.commit()

    record_audit_event(
        db,
        action="user.course_unassign",
        actor_user_id=current_admin.id,
        actor_role=current_admin.role,
        target_user_id=target.id,
        target_resource=f"course:{course.code}",
        ip_address=get_client_ip(request),
    )
    return {"status": "removed", "user_id": str(target.id), "course_code": course.code}
