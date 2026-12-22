
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.auth import require_admin
from app.core.database import get_db
from app.models.course import Course
from app.models.user import User
from app.services.database.repositories import CourseRepository


router = APIRouter(
    prefix="/courses",
    tags=["Courses"],
)


class CourseCreate(BaseModel):
    code: str = Field(min_length=1, max_length=50)
    name: str = Field(min_length=1, max_length=255)
    description: str | None = None


@router.post("")
def create_course(
    data: CourseCreate,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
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
        description=data.description,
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
    courses = db.scalars(
        select(Course).order_by(Course.code)
    ).all()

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
