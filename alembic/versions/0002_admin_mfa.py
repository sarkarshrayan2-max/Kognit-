"""Add optional TOTP MFA columns to users.

Revision ID: 0002_admin_mfa
Revises: 0001_initial_user_management
Create Date: 2026-12-24
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0002_admin_mfa"
down_revision: Union[str, None] = "0001_initial_user_management"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS mfa_enabled BOOLEAN NOT NULL DEFAULT false")
    op.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS mfa_secret_encrypted TEXT")
    op.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS mfa_recovery_hashes JSONB")


def downgrade() -> None:
    op.execute("ALTER TABLE users DROP COLUMN IF EXISTS mfa_recovery_hashes")
    op.execute("ALTER TABLE users DROP COLUMN IF EXISTS mfa_secret_encrypted")
    op.execute("ALTER TABLE users DROP COLUMN IF EXISTS mfa_enabled")
