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

#gateway to postgre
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


def get_db() -> Generator[Session, None, None]: #gives each request a database session
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    from app.models import (
        user,
        course,
        document,
        chat,
        memory,
    )

    Base.metadata.create_all(bind=engine)

    # Ensure existing installations have the role column
    with engine.begin() as conn:
        conn.execute(
            text(
                "ALTER TABLE users "
                "ADD COLUMN IF NOT EXISTS role VARCHAR(32) NOT NULL DEFAULT 'student'"
            )
        )

    db = SessionLocal()
    try:
        # Seed default courses when missing so fresh installs work immediately
        existing_codes = set(
            db.scalars(select(course.Course.code)).all()
        )
        added_courses = 0
        for code, name, description in DEFAULT_COURSES:
            if code not in existing_codes:
                db.add(
                    course.Course(
                        code=code,
                        name=name,
                        description=description,
                    )
                )
                added_courses += 1
        if added_courses:
            db.commit()
            logger.info("Seeded %d default courses.", added_courses)

        # Optional initial admin account from environment variables
        admin_email = (os.getenv("ADMIN_EMAIL") or "").strip().lower()
        admin_password = os.getenv("ADMIN_PASSWORD") or ""
        admin_name = (os.getenv("ADMIN_NAME") or "Admin").strip() or "Admin"

        if admin_email and admin_password:
            existing_admin = db.scalar(
                select(user.User).where(user.User.email == admin_email)
            )
            if existing_admin is None:
                from app.api.auth import hash_password

                db.add(
                    user.User(
                        email=admin_email,
                        name=admin_name,
                        password_hash=hash_password(admin_password),
                        role="admin",
                    )
                )
                db.commit()
                logger.info("Seeded initial admin account: %s", admin_email)
            elif (existing_admin.role or "student").lower() != "admin":
                existing_admin.role = "admin"
                db.commit()
                logger.info("Promoted configured admin account: %s", admin_email)
    except Exception:
        db.rollback()
        logger.exception("Database seeding encountered an error")
    finally:
        db.close()