import uuid
from datetime import date
from types import SimpleNamespace
from unittest.mock import MagicMock

from app.models.attendance import AttendanceRecord
from app.models.usage import AttendancePolicyConfig
from app.models.user import User
from app.services.management.attendance_policy import (
    calculate_attendance_stats,
    evaluate_student_attendance_policy,
)
from app.services.management.csv_importer import import_attendance_csv
from app.services.management.quota_manager import resolve_effective_quota


def test_attendance_stats_and_policy_tiers(monkeypatch):
    stu_id = uuid.uuid4()
    db = MagicMock()
    policy = AttendancePolicyConfig(
        id=1,
        normal_threshold=75.0,
        reduced_threshold=50.0,
        reduced_quota_ratio=0.5,
        below_threshold_action="manual_review",
    )
    monkeypatch.setattr("app.services.management.attendance_policy.get_attendance_policy", lambda _db: policy)

    # 80% attendance -> normal
    db.scalars.return_value.all.return_value = [
        AttendanceRecord(student_id=stu_id, course_id=1, attendance_date=date(2026, 12, i), status=("absent" if i == 1 else "present"))
        for i in range(1, 6)
    ]
    res_hi = evaluate_student_attendance_policy(db, stu_id)
    assert res_hi["percentage"] == 80.0
    assert res_hi["policy_action"] == "normal"
    assert res_hi["quota_multiplier"] == 1.0

    # 60% attendance -> reduced_quota
    db.scalars.return_value.all.return_value = [
        AttendanceRecord(student_id=stu_id, course_id=1, attendance_date=date(2026, 12, i), status=("absent" if i <= 2 else "present"))
        for i in range(1, 6)
    ]
    res_mid = evaluate_student_attendance_policy(db, stu_id)
    assert res_mid["percentage"] == 60.0
    assert res_mid["policy_action"] == "reduced_quota"
    assert res_mid["quota_multiplier"] == 0.5

    # 20% attendance -> manual_review (never permanent lock)
    db.scalars.return_value.all.return_value = [
        AttendanceRecord(student_id=stu_id, course_id=1, attendance_date=date(2026, 12, i), status=("present" if i == 1 else "absent"))
        for i in range(1, 6)
    ]
    res_low = evaluate_student_attendance_policy(db, stu_id)
    assert res_low["percentage"] == 20.0
    assert res_low["policy_action"] == "manual_review"


def test_quota_resolution_with_override_and_attendance(monkeypatch):
    stu = User(
        id=uuid.uuid4(),
        email="stu@example.com",
        role="student",
        quota_per_minute=20,
        quota_per_day=200,
    )
    db = MagicMock()
    monkeypatch.setattr("app.services.management.quota_manager.get_role_quota", lambda _db, _r: (12, 150))
    monkeypatch.setattr(
        "app.services.management.quota_manager.evaluate_student_attendance_policy",
        lambda _db, _uid: {"percentage": 60.0, "policy_action": "reduced_quota", "quota_multiplier": 0.5},
    )
    q = resolve_effective_quota(db, stu)
    assert q["source"] == "user_override"
    assert q["per_minute_limit"] == 10
    assert q["per_day_limit"] == 100
    assert q["attendance_policy_action"] == "reduced_quota"


def test_csv_importer_validates_headers_and_deduplicates():
    db = MagicMock()
    # Missing required columns
    bad = import_attendance_csv(db, csv_text="foo,bar\n1,2\n", filename="bad.csv", imported_by=uuid.uuid4())
    assert "error" in bad

    stu = SimpleNamespace(id=uuid.uuid4(), email="s1@example.com")
    course = SimpleNamespace(id=1, code="DBMS")
    # Simulate: first row new (None), second row duplicate (existing object), third row unknown student
    db.scalar.side_effect = [stu, course, None, object(), None]

    csv_data = (
        "email,course_code,date,status\n"
        "s1@example.com,DBMS,2026-12-01,present\n"
        "s1@example.com,DBMS,2026-12-01,present\n"
        "missing@example.com,DBMS,2026-12-02,absent\n"
    )
    res = import_attendance_csv(db, csv_text=csv_data, filename="att.csv", imported_by=uuid.uuid4())
    assert res["rows_total"] == 3
    assert res["rows_imported"] == 1
    assert res["rows_skipped"] == 1
    assert res["rows_failed"] == 1
