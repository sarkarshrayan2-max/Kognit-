from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.auth import require_admin
from app.core.database import get_db
from app.core.logging import audit_log
from app.core.rate_limit import check_admin_rate_limit, get_client_ip
from app.models.course import Course
from app.models.user import User
from app.services.database.repositories import CourseRepository

router = APIRouter(
    prefix="/courses",
    tags=["Courses"],
)


class CourseCreate(BaseModel):
    code: str = Field(min_length=1, max_length=50, pattern=r"^[a-zA-Z0-9_-]+$")
    name: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=1000)


@router.post("")
def create_course(
    data: CourseCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    check_admin_rate_limit(str(current_admin.id))
    code = data.code.strip().upper()
    name = data.name.strip()

    if not code or not name:
        raise HTTPException(
            status_code=400,
            detail="Course code and name cannot be empty",
        )

    existing = CourseRepository.get_by_code(db, code)

    if existing:
        raise HTTPException(
            status_code=409,
            detail="Course already exists",
        )

    course = CourseRepository.create(
        db=db,
        code=code,
        name=name,
        description=data.description.strip() if data.description else None,
    )

    audit_log(
        "course.create",
        outcome="success",
        user_id=str(current_admin.id),
        role=current_admin.role,
        client_ip=get_client_ip(request),
        metadata={"course_code": course.code},
    )

    return {
        "id": course.id,
        "code": course.code,
        "name": course.name,
        "description": course.description,
    }


@router.get("")
def list_courses(
    db: Session = Depends(get_db),
):
    courses = db.scalars(select(Course).order_by(Course.code)).all()

    return {
        "courses": [
            {
                "id": course.id,
                "code": course.code,
                "name": course.name,
                "description": course.description,
            }
            for course in courses
        ],
        "count": len(courses),
    }
