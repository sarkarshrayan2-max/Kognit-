from collections.abc import Generator
import logging
import os

from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings

logger = logging.getLogger("kognit.database")

DEFAULT_COURSES = [
    ("DBMS", "Database Management Systems", "SQL, relational algebra, normalization, and transactions."),
    ("COA", "Computer Organization and Architecture", "CPU design, pipelining, memory hierarchy, and arithmetic."),
    ("OS", "Operating Systems", "Processes, scheduling, deadlocks, and virtual memory."),
    ("ML", "Machine Learning", "Neural networks, attention mechanisms, and model training."),
    ("DSP", "Digital Signal Processing", "Sampling, Fourier transforms, and digital filters."),
    ("CIRCUITS", "Electronic Circuits and Network Analysis", "Diodes, transistors, amplifiers, and circuit analysis."),
    ("EMT", "Electromagnetic Theory and Transmission Lines", "Maxwell equations, waves, and transmission lines."),
    ("IOT", "Internet of Things and Embedded Systems", "Sensors, protocols, MQTT, and embedded architectures."),
]

DATABASE_URL = (
    f"postgresql+psycopg://"
    f"{settings.postgres_user}:"
    f"{settings.postgres_password}@"
    f"{settings.postgres_host}:"
    f"{settings.postgres_port}/"
    f"{settings.postgres_db}"
)

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20,
    echo=False,
)

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False,
)


class Base(DeclarativeBase):
    pass


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _apply_compatible_ddl() -> None:
    """Idempotently add new columns for existing local installations without dropping data."""
    statements = [
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS role VARCHAR(32) NOT NULL DEFAULT 'student'",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS account_status VARCHAR(32) NOT NULL DEFAULT 'active'",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS email_verified BOOLEAN NOT NULL DEFAULT false",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS suspension_reason TEXT",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS suspended_by UUID REFERENCES users(id) ON DELETE SET NULL",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS suspended_at TIMESTAMPTZ",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS suspension_expires_at TIMESTAMPTZ",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS quota_per_minute INTEGER",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS quota_per_day INTEGER",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS reset_token_hash VARCHAR(128)",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS reset_token_expires_at TIMESTAMPTZ",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS verification_token_hash VARCHAR(128)",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS mfa_enabled BOOLEAN NOT NULL DEFAULT false",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS mfa_secret_encrypted TEXT",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS mfa_recovery_hashes JSONB",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS last_login_at TIMESTAMPTZ",
        "ALTER TABLE documents ADD COLUMN IF NOT EXISTS uploaded_by UUID REFERENCES users(id) ON DELETE SET NULL",
        "ALTER TABLE messages ADD COLUMN IF NOT EXISTS is_unanswered BOOLEAN NOT NULL DEFAULT false",
    ]
    with engine.begin() as conn:
        for stmt in statements:
            conn.execute(text(stmt))


def init_db() -> None:
    from app.models import (
        attendance,
        audit_log,
        chat,
        course,
        document,
        memory,
        usage,
        user,
        user_invitation,
    )

    Base.metadata.create_all(bind=engine)
    _apply_compatible_ddl()

    db = SessionLocal()
    try:
        # Seed default courses when missing
        existing_codes = set(db.scalars(select(course.Course.code)).all())
        added_courses = 0
        for code, name, description in DEFAULT_COURSES:
            if code not in existing_codes:
                db.add(course.Course(code=code, name=name, description=description))
                added_courses += 1
        if added_courses:
            db.commit()
            logger.info("Seeded %d default courses.", added_courses)

        # Seed default per-role quotas
        default_quotas = {
            "super_admin": (settings.quota_super_admin_per_minute, settings.quota_super_admin_per_day),
            "admin": (settings.quota_admin_per_minute, settings.quota_admin_per_day),
            "teacher": (settings.quota_teacher_per_minute, settings.quota_teacher_per_day),
            "student": (settings.quota_student_per_minute, settings.quota_student_per_day),
        }
        existing_roles = set(db.scalars(select(usage.RoleQuotaConfig.role)).all())
        for role_name, (per_min, per_day) in default_quotas.items():
            if role_name not in existing_roles:
                db.add(
                    usage.RoleQuotaConfig(
                        role=role_name,
                        per_minute_limit=per_min,
                        per_day_limit=per_day,
                    )
                )
        if db.new:
            db.commit()

        # Seed default attendance policy config
        if db.get(usage.AttendancePolicyConfig, 1) is None:
            db.add(
                usage.AttendancePolicyConfig(
                    id=1,
                    normal_threshold=settings.default_attendance_normal_threshold,
                    reduced_threshold=settings.default_attendance_reduced_threshold,
                    reduced_quota_ratio=settings.default_attendance_reduced_ratio,
                    below_threshold_action=settings.default_attendance_below_action,
                )
            )
            db.commit()

        # Optional initial super_admin account from environment variables
        sa_email = (os.getenv("SUPER_ADMIN_EMAIL") or "").strip().lower()
        sa_password = os.getenv("SUPER_ADMIN_PASSWORD") or ""
        sa_name = (os.getenv("SUPER_ADMIN_NAME") or "Super Admin").strip() or "Super Admin"
        if sa_email and sa_password:
            existing_sa = db.scalar(select(user.User).where(user.User.email == sa_email))
            if existing_sa is None:
                from app.api.auth import hash_password

                db.add(
                    user.User(
                        email=sa_email,
                        name=sa_name,
                        password_hash=hash_password(sa_password),
                        role="super_admin",
                        account_status="active",
                        email_verified=True,
                    )
                )
                db.commit()
                logger.info("Seeded initial super_admin account.")
            elif existing_sa.role != "super_admin":
                existing_sa.role = "super_admin"
                existing_sa.account_status = "active"
                db.commit()

        # Optional initial admin account from environment variables
        admin_email = (os.getenv("ADMIN_EMAIL") or "").strip().lower()
        admin_password = os.getenv("ADMIN_PASSWORD") or ""
        admin_name = (os.getenv("ADMIN_NAME") or "Admin").strip() or "Admin"
        if admin_email and admin_password:
            existing_admin = db.scalar(select(user.User).where(user.User.email == admin_email))
            if existing_admin is None:
                from app.api.auth import hash_password

                db.add(
                    user.User(
                        email=admin_email,
                        name=admin_name,
                        password_hash=hash_password(admin_password),
                        role="admin",
                        account_status="active",
                        email_verified=True,
                    )
                )
                db.commit()
                logger.info("Seeded initial admin account.")
    except Exception:
        db.rollback()
        logger.exception("Database seeding encountered an error")
    finally:
        db.close()
