"""Safe CSV importer for student attendance records with validation and deduplication."""

from __future__ import annotations

import csv
import io
import uuid
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.attendance import AttendanceImportBatch, AttendanceRecord
from app.models.course import Course
from app.models.user import User

VALID_ATTENDANCE_STATUSES = {"present", "absent", "late", "excused"}
MAX_CSV_ROWS = 5000


def import_attendance_csv(
    db: Session,
    *,
    csv_text: str,
    filename: str,
    imported_by: uuid.UUID,
) -> dict:
    """Parse and import attendance CSV rows: columns = email,course_code,date,status."""
    reader = csv.DictReader(io.StringIO(csv_text.lstrip("\ufeff")))
    required_cols = {"email", "course_code", "date", "status"}
    if not reader.fieldnames:
        return {"error": "CSV file is empty or missing header row."}

    normalized_headers = {h.strip().lower() for h in reader.fieldnames if h}
    missing = required_cols - normalized_headers
    if missing:
        return {"error": f"Missing required CSV columns: {', '.join(sorted(missing))}"}

    batch = AttendanceImportBatch(
        filename=filename[:255],
        imported_by=imported_by,
        rows_total=0,
        rows_imported=0,
        rows_skipped=0,
        rows_failed=0,
    )
    db.add(batch)
    db.flush()

    user_cache: dict[str, User | None] = {}
    course_cache: dict[str, Course | None] = {}
    errors: list[dict] = []

    for row_num, raw_row in enumerate(reader, start=2):
        if row_num - 1 > MAX_CSV_ROWS:
            errors.append({"row": row_num, "error": f"Maximum {MAX_CSV_ROWS} rows per import exceeded."})
            break

        batch.rows_total += 1
        row = {str(k).strip().lower(): str(v or "").strip() for k, v in raw_row.items() if k}

        email = row.get("email", "").lower()
        course_code = row.get("course_code", "").upper()
        raw_date = row.get("date", "")
        att_status = row.get("status", "").lower()

        if not email or not course_code or not raw_date or att_status not in VALID_ATTENDANCE_STATUSES:
            batch.rows_failed += 1
            errors.append({"row": row_num, "error": "Invalid email, course_code, date, or status."})
            continue

        try:
            att_date = date.fromisoformat(raw_date)
        except ValueError:
            batch.rows_failed += 1
            errors.append({"row": row_num, "error": f"Invalid ISO date: {raw_date}"})
            continue

        if email not in user_cache:
            user_cache[email] = db.scalar(select(User).where(User.email == email))
        student = user_cache[email]
        if student is None:
            batch.rows_failed += 1
            errors.append({"row": row_num, "error": f"Student not found: {email}"})
            continue

        if course_code not in course_cache:
            course_cache[course_code] = db.scalar(select(Course).where(Course.code == course_code))
        course = course_cache[course_code]
        if course is None:
            batch.rows_failed += 1
            errors.append({"row": row_num, "error": f"Course not found: {course_code}"})
            continue

        existing = db.scalar(
            select(AttendanceRecord).where(
                AttendanceRecord.student_id == student.id,
                AttendanceRecord.course_id == course.id,
                AttendanceRecord.attendance_date == att_date,
            )
        )
        if existing is not None:
            batch.rows_skipped += 1
            continue

        db.add(
            AttendanceRecord(
                student_id=student.id,
                course_id=course.id,
                attendance_date=att_date,
                status=att_status,
                import_source=filename[:255],
                batch_id=batch.id,
            )
        )
        batch.rows_imported += 1

    db.commit()
    db.refresh(batch)

    return {
        "batch_id": batch.id,
        "filename": batch.filename,
        "rows_total": batch.rows_total,
        "rows_imported": batch.rows_imported,
        "rows_skipped": batch.rows_skipped,
        "rows_failed": batch.rows_failed,
        "errors": errors[:50],
    }
