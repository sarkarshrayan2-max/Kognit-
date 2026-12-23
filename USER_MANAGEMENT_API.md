# KOGNIT User Management API Reference

All `/management/*` endpoints enforce live database `role` and `account_status` checks, HttpOnly cookie + CSRF protection (or Bearer token), rate limiting, and persistent audit logging.

- **Auth extensions**
  - `POST /auth/password-reset/request` — issue hashed reset token (generic response).
  - `POST /auth/password-reset/confirm` — reset password with valid unexpired token.
  - `POST /auth/register` — controlled registration (`open` / `approval_required` / `invite_only`), enforces allowed email domains and ignores client-supplied role.
- **Users** (`/management/users`)
  - `GET /management/users?search=&role=&account_status=&page=&page_size=` (`admin+`)
  - `POST /management/users` (`admin+`, role-hierarchy enforced)
  - `POST /management/users/invitations` (`admin+`, role-hierarchy enforced)
  - `GET /management/users/{user_id}` (`admin+`)
  - `PATCH /management/users/{user_id}` (`admin+`)
  - `DELETE /management/users/{user_id}` — deactivates user (`admin+`, protects last `super_admin`)
  - `POST /management/users/{user_id}/courses` / `DELETE /management/users/{user_id}/courses/{course_code}` (`admin+`)
- **Roles** (`/management/roles`)
  - `GET /management/roles` (`admin+`)
  - `PUT /management/roles/{user_id}` (`admin+`, enforces hierarchy & last `super_admin`)
- **Suspensions** (`/management/suspensions`)
  - `POST /management/suspensions/{user_id}/suspend` (`admin+`)
  - `POST /management/suspensions/{user_id}/reactivate` (`admin+`)
- **Activity & Audit**
  - `GET /management/activity?student_id=&course_code=&days=&limit=` (`teacher+`, retention-capped, audited)
  - `GET /management/audit-logs?action=&limit=` (`admin+`)
- **Analytics**
  - `GET /management/analytics` (`teacher+`, scoped by role)
- **Attendance** (`/management/attendance`)
  - `POST /management/attendance/import` — UTF-8 CSV (`email,course_code,date,status`) (`admin+`)
  - `GET /management/attendance/batches` (`admin+`)
  - `GET /management/attendance/records` (`admin+`)
  - `GET /management/attendance/students/{user_id}` (`admin+`)
  - `GET /management/attendance/policy` (`admin+`)
  - `PUT /management/attendance/policy` (`super_admin`)
- **Quotas** (`/management/quotas`)
  - `GET /management/quotas/roles` (`admin+`)
  - `PUT /management/quotas/roles/{role}` (`super_admin`)
  - `PUT /management/quotas/users/{user_id}` (`admin+`, hierarchy enforced)
