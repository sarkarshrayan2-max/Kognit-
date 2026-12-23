# KOGNIT User Management & RBAC Implementation

## Overview
Extended KOGNIT with four-role RBAC (`super_admin`, `admin`, `teacher`, `student`), controlled registration/invitations, account suspension with automatic expiry, last-Super-Admin safeguards, teacher/student course assignments, per-role & per-user quotas, configurable attendance policies & CSV import, privacy-aware student activity tracking, persistent audit logs, and real DB analytics.

## Protected Files
Untouched: `app/services/retrieval/{dense,sparse,fusion,reranker}.py`, `evaluation/baselines/baseline_v1/`, `evaluation/dataset/rag_eval_v1.jsonl`, `evaluation/dataset/source_manifest.json`.

## New Database Tables & Columns
- Extended `users`: `account_status`, `email_verified`, `suspension_reason`, `suspended_by`, `suspended_at`, `suspension_expires_at`, `quota_per_minute`, `quota_per_day`, `reset_token_hash`, `reset_token_expires_at`, `verification_token_hash`, `last_login_at`.
- Extended `documents`: `uploaded_by`.
- Extended `messages`: `is_unanswered`.
- New tables: `teacher_course_assignments`, `student_course_enrollments`, `audit_logs`, `attendance_import_batches`, `attendance_records`, `attendance_appeals`, `user_invitations`, `usage_records`, `role_quota_configs`, `attendance_policy_configs`.
- Migrations: `alembic.ini`, `alembic/env.py`, `alembic/script.py.mako`, `alembic/versions/0001_initial_user_management.py`. `init_db()` also applies idempotent DDL so existing local volumes upgrade cleanly without data loss.

## New Backend Modules
- Services (`app/services/management/`): `permissions.py`, `audit_service.py`, `suspension.py`, `user_management.py`, `quota_manager.py`, `attendance_policy.py`, `csv_importer.py`, `activity_tracker.py`, `analytics.py`.
- API (`app/api/management/`): `users.py`, `roles.py`, `suspensions.py`, `activity.py`, `analytics.py`, `attendance.py`, `quotas.py`.

## New Frontend Pages
- `frontend/src/components/admin/AdminNav.jsx`
- `frontend/src/pages/admin/{UsersPage,UserDetailsPage,RolesPage,ActivityPage,AttendancePage,AnalyticsPage,QuotaSettingsPage}.jsx`
- Preserved existing `AdminPage.jsx` document upload & course analytics workflow, expanded to `super_admin`/`admin`/`teacher`.
