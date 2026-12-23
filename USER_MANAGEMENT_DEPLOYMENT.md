# KOGNIT User Management Deployment Guide

## Environment Variables
- `SUPER_ADMIN_EMAIL`, `SUPER_ADMIN_PASSWORD`, `SUPER_ADMIN_NAME` — optional bootstrap of the first `super_admin`.
- `ALLOWED_EMAIL_DOMAINS` — comma-separated institutional domains (empty allows any domain locally).
- `REGISTRATION_MODE` — `open` (default), `approval_required`, or `invite_only`.
- `ENFORCE_COURSE_ENROLLMENT` — `false` (default for local dev) or `true` (strict enrollment check).
- `ACTIVITY_RETENTION_DAYS` — default `30`.
- `QUOTA_{SUPER_ADMIN,ADMIN,TEACHER,STUDENT}_PER_{MINUTE,DAY}` — default role limits.
- `DEFAULT_ATTENDANCE_NORMAL_THRESHOLD` (`75`), `DEFAULT_ATTENDANCE_REDUCED_THRESHOLD` (`50`), `DEFAULT_ATTENDANCE_REDUCED_RATIO` (`0.5`), `DEFAULT_ATTENDANCE_BELOW_ACTION` (`manual_review`).

## Database Migration
- On local startup, `init_db()` safely creates new tables and adds new columns via `ALTER TABLE ... ADD COLUMN IF NOT EXISTS` without deleting existing data.
- For production Alembic migrations (once `alembic` is added to the environment):
  ```bash
  alembic upgrade head
  # rollback last revision:
  alembic downgrade -1
  ```

## Post-Deployment Note
- Password reset token delivery (SMTP/email provider) and email verification link delivery are not wired locally — tokens are stored hashed in PostgreSQL ready for an email provider integration.
