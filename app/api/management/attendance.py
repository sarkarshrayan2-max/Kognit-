from datetime import date

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.auth import require_admin, require_super_admin
from app.core.database import get_db
from app.core.rate_limit import check_admin_rate_limit, get_client_ip
from app.models.attendance import AttendanceAppeal, AttendanceImportBatch, AttendanceRecord
from app.models.course import Course
from app.models.user import User
from app.services.management.attendance_policy import (
    calculate_attendance_stats,
    evaluate_student_attendance_policy,
    get_attendance_policy,
)
from app.services.management.audit_service import record_audit_event
from app.services.management.csv_importer import import_attendance_csv
from app.services.management.user_management import get_user_or_404

router = APIRouter(prefix="/attendance")

MAX_CSV_BYTES = 5 * 1024 * 1024


class PolicyUpdateRequest(BaseModel):
    normal_threshold: float = Field(ge=0.0, le=100.0)
    reduced_threshold: float = Field(ge=0.0, le=100.0)
    reduced_quota_ratio: float = Field(ge=0.1, le=1.0)
    below_threshold_action: str = Field(
        pattern="^(warning|reduced_quota|temporary_restriction|manual_review)$"
    )


class AppealResolveRequest(BaseModel):
    status: str = Field(pattern="^(approved|rejected|pending)$")
    resolution_note: str | None = Field(default=None, max_length=1000)


@router.post("/import")
async def import_csv(
    request: Request,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    check_admin_rate_limit(str(current_admin.id))
    filename = file.filename or "attendance.csv"
    if not filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only CSV files are allowed.")

    raw = await file.read(MAX_CSV_BYTES + 1)
    if len(raw) > MAX_CSV_BYTES:
        raise HTTPException(status_code=413, detail="Maximum CSV size is 5 MB.")

    try:
        csv_text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise HTTPException(status_code=400, detail="CSV file must be UTF-8 encoded.")

    result = import_attendance_csv(
        db,
        csv_text=csv_text,
        filename=filename,
        imported_by=current_admin.id,
    )
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])

    record_audit_event(
        db,
        action="attendance.csv_import",
        actor_user_id=current_admin.id,
        actor_role=current_admin.role,
        target_resource=f"attendance_batch:{result['batch_id']}",
        ip_address=get_client_ip(request),
        details={
            "imported": result["rows_imported"],
            "skipped": result["rows_skipped"],
            "failed": result["rows_failed"],
        },
    )
    return result


@router.get("/batches")
def list_import_batches(
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    batches = list(
        db.scalars(
            select(AttendanceImportBatch).order_by(AttendanceImportBatch.created_at.desc()).limit(50)
        ).all()
    )
    return {
        "batches": [
            {
                "id": b.id,
                "filename": b.filename,
                "rows_total": b.rows_total,
                "rows_imported": b.rows_imported,
                "rows_skipped": b.rows_skipped,
                "rows_failed": b.rows_failed,
                "created_at": b.created_at.isoformat() if b.created_at else None,
            }
            for b in batches
        ]
    }


@router.get("/students/{user_id}")
def get_student_attendance(
    user_id: str,
    course_code: str | None = Query(default=None),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    student = get_user_or_404(db, user_id)
    course_id = None
    if course_code:
        course = db.scalar(select(Course).where(Course.code == course_code.strip().upper()))
        if course:
            course_id = course.id

    stats = calculate_attendance_stats(
        db,
        student.id,
        course_id=course_id,
        start_date=start_date,
        end_date=end_date,
    )
    policy = evaluate_student_attendance_policy(db, student.id, course_id=course_id)
    return {"user_id": str(student.id), "stats": stats, "policy": policy}


@router.get("/policy")
def get_policy(
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    cfg = get_attendance_policy(db)
    return {
        "normal_threshold": cfg.normal_threshold,
        "reduced_threshold": cfg.reduced_threshold,
        "reduced_quota_ratio": cfg.reduced_quota_ratio,
        "below_threshold_action": cfg.below_threshold_action,
    }


@router.put("/policy")
def update_policy(
    payload: PolicyUpdateRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_sa: User = Depends(require_super_admin),
):
    if payload.reduced_threshold > payload.normal_threshold:
        raise HTTPException(
            status_code=400,
            detail="reduced_threshold cannot exceed normal_threshold.",
        )
    cfg = get_attendance_policy(db)
    cfg.normal_threshold = payload.normal_threshold
    cfg.reduced_threshold = payload.reduced_threshold
    cfg.reduced_quota_ratio = payload.reduced_quota_ratio
    cfg.below_threshold_action = payload.below_threshold_action
    cfg.updated_by = current_sa.id
    db.add(cfg)
    db.commit()
    db.refresh(cfg)

    record_audit_event(
        db,
        action="attendance.policy_update",
        actor_user_id=current_sa.id,
        actor_role=current_sa.role,
        target_resource="attendance_policy:1",
        ip_address=get_client_ip(request),
        details=payload.model_dump(),
    )
    return {
        "normal_threshold": cfg.normal_threshold,
        "reduced_threshold": cfg.reduced_threshold,
        "reduced_quota_ratio": cfg.reduced_quota_ratio,
        "below_threshold_action": cfg.below_threshold_action,
    }


@router.get("/records")
def list_attendance_records(
    course_code: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    stmt = (
        select(AttendanceRecord, User, Course)
        .join(User, AttendanceRecord.student_id == User.id)
        .join(Course, AttendanceRecord.course_id == Course.id)
        .order_by(AttendanceRecord.attendance_date.desc())
    )
    if course_code:
        stmt = stmt.where(Course.code == course_code.strip().upper())
    rows = db.execute(stmt.limit(limit)).all()
    return {
        "records": [
            {
                "id": rec.id,
                "student_email": u.email,
                "student_name": u.name,
                "course_code": c.code,
                "date": rec.attendance_date.isoformat(),
                "status": rec.status,
                "import_source": rec.import_source,
            }
            for rec, u, c in rows
        ]
    }
