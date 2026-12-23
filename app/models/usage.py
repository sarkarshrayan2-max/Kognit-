import uuid
from datetime import date, datetime

from sqlalchemy import (
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class UsageRecord(Base):
    __tablename__ = "usage_records"
    __table_args__ = (
        UniqueConstraint("user_id", "usage_date", "course_code", name="uq_usage_user_date_course"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    usage_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    course_code: Mapped[str] = mapped_column(String(50), nullable=False, default="GENERAL", index=True)
    request_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    token_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    estimated_cost_usd: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class RoleQuotaConfig(Base):
    __tablename__ = "role_quota_configs"

    role: Mapped[str] = mapped_column(String(32), primary_key=True)
    per_minute_limit: Mapped[int] = mapped_column(Integer, nullable=False, default=12)
    per_day_limit: Mapped[int] = mapped_column(Integer, nullable=False, default=150)
    updated_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class AttendancePolicyConfig(Base):
    __tablename__ = "attendance_policy_configs"

    id: Mapped[int] = mapped_column(primary_key=True, default=1)
    normal_threshold: Mapped[float] = mapped_column(Float, nullable=False, default=75.0)
    reduced_threshold: Mapped[float] = mapped_column(Float, nullable=False, default=50.0)
    reduced_quota_ratio: Mapped[float] = mapped_column(Float, nullable=False, default=0.5)
    below_threshold_action: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="manual_review",
    )
    updated_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
