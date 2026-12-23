# KOGNIT — Admin & Super Admin Operations Guide

A single reference handbook for **Super Admins** and **Admins** running KOGNIT.

---

## 1. Quick Access URLs (Localhost)

| Area | URL | Who Can Access |
|---|---|---|
| Student Chat UI | `http://localhost:5500/` | All authenticated users |
| Knowledge Base (Upload & Documents) | `http://localhost:5500/admin` | `super_admin`, `admin`, `teacher` |
| User Management | `http://localhost:5500/admin/users` | `super_admin`, `admin` |
| User Details (role, courses, quota) | `http://localhost:5500/admin/users/:userId` | `super_admin`, `admin` |
| Student Activity & Audit Logs | `http://localhost:5500/admin/activity` | Activity: `teacher+` · Audit Logs: `admin+` |
| System Analytics | `http://localhost:5500/admin/analytics` | `teacher+` (scoped by role) |
| Role Quotas | `http://localhost:5500/admin/quotas` | View: `admin+` · Edit: `super_admin` |
| Documentation & Permission Matrix | `http://localhost:5500/admin/docs` | `super_admin`, `admin`, `teacher` |
| API Docs *(disabled in production)* | `http://localhost:8000/docs` | Local development only |
| Health Check | `http://localhost:8000/health` | Public |

> Navigation uses the collapsible tree sidebar on the left: **Home** (`Upload & Documents`, `Course Analytics`) and **Administration** (`Users`, `Activity & Audit`, `System Analytics`, `Quotas`, `Documentation`). Attendance is intentionally managed **outside KOGNIT** by teachers.

---

## 2. Roles & Permission Matrix

KOGNIT enforces **four roles** directly on the backend using the **live database role** (never stale JWT role claims):

- **`super_admin`** — Full institutional control, policy configuration, and admin management.
- **`admin`** — Manages teachers, students, documents, attendance imports, and day-to-day operations.
- **`teacher`** — Manages PDFs and views student activity/analytics **only for assigned courses**.
- **`student`** — Uses the AI assistant within assigned courses and configured quotas.

| Capability | `super_admin` | `admin` | `teacher` | `student` |
|---|---|---|---|---|
| Create / edit / demote `super_admin` | Yes *(last active protected)* | No | No | No |
| Create / edit / deactivate `admin` | Yes | No | No | No |
| Create / edit / deactivate `teacher` & `student` | Yes | Yes | No | No |
| Suspend / reactivate accounts | Yes *(not self / last `super_admin`)* | `teacher` & `student` only | No | No |
| Create invitations (`/management/users/invitations`) | All roles | `teacher` & `student` only | No | No |
| Assign courses to teachers / enroll students | Yes | Yes | No | No |
| Create courses (`POST /courses`) | Yes | Yes | No | No |
| Upload / delete PDFs | All courses | All courses | Assigned courses only | No |
| View ingestion job status (`/documents/jobs/:id`) | Yes | Yes | No | No |
| Download / preview course PDFs | Yes | Yes | Yes | Yes *(authenticated)* |
| Import attendance CSV | Yes | Yes | No | No |
| View attendance records & student stats | Yes | Yes | No | No |
| Edit attendance policy thresholds | Yes | No | No | No |
| Edit role-wide quotas | Yes | No | No | No |
| Override individual user quotas | Yes | `teacher` & `student` only | No | No |
| View student activity | All *(audited)* | All *(audited)* | Assigned courses *(audited)* | Own only |
| View persistent audit logs | Yes | Yes | No | No |
| View institutional analytics | Full | Full | Assigned courses | No |
| Use AI assistant (`/chat/stream`) | Yes *(quota)* | Yes *(quota)* | Yes *(quota)* | Yes *(quota + course access)* |

---

## 3. Built-In Safeguards (Cannot Be Bypassed)

- **Last active `super_admin` protection:** Cannot be demoted, suspended, or deactivated.
- **No self-sabotage:** You cannot suspend or deactivate your own account.
- **No privilege escalation:**
  - `admin` cannot create, promote anyone to, modify, suspend, or override quotas for `super_admin` or another `admin`.
  - Users cannot pick or send a `role` during registration (`POST /auth/register`).
- **Live suspension enforcement:** Suspended, pending-approval, or deactivated accounts are immediately blocked from login **and** from any authenticated endpoint — even if they already hold a valid JWT cookie.
- **Automatic suspension expiry:** If `suspension_expires_at` is set in the future, the account is automatically reactivated on its next request after that timestamp, and a `user.suspension_auto_expired` audit event is recorded.
- **HttpOnly cookie + CSRF auth:** Auth tokens are never stored in `localStorage`. All state-changing requests (`POST`, `PUT`, `PATCH`, `DELETE`) verify `Origin`/`Referer` and the `X-CSRF-Token` double-submit header.
- **Persistent audit trail:** User creation, role changes, suspensions, reactivations, course assignments, document uploads/deletions, CSV imports, policy updates, quota changes, and staff views of student activity are stored in PostgreSQL `audit_logs`.

---

## 4. Bootstrapping the First Super Admin & Admin

Set in `.env` before starting the backend (never commit `.env`):

```env
SUPER_ADMIN_EMAIL=superadmin@yourcollege.edu
SUPER_ADMIN_PASSWORD=<strong-password-12+-chars>
SUPER_ADMIN_NAME=Principal Admin

ADMIN_EMAIL=admin@yourcollege.edu
ADMIN_PASSWORD=<strong-password-12+-chars>
ADMIN_NAME=Department Admin
```

Restart the backend after editing `.env`:
```bash
docker compose up -d --no-deps backend
```

> **Note:** On fresh startups, `init_db()` seeds the 8 default courses, 4 default `role_quota_configs`, and the default `attendance_policy_configs` row automatically without deleting existing data.

---

## 5. Day-to-Day Admin Workflows

### A. User Management & Controlled Registration
- Create users directly from **Administration → Users** (`/admin/users`).
- Password rules: **8 to 72 UTF-8 bytes**, containing at least **one letter and one number**.
- Registration mode (`REGISTRATION_MODE` in `.env`):
  - `open` *(default for local dev)*: anyone allowed by `ALLOWED_EMAIL_DOMAINS` can register as `student`.
  - `approval_required`: newly registered accounts start as `pending_approval` until an admin activates them.
  - `invite_only`: requires a valid, unexpired single-use invitation token created via `POST /management/users/invitations`.
- `ALLOWED_EMAIL_DOMAINS`: comma-separated list (e.g., `college.edu,ac.in`). Empty allows any domain locally.

### B. Course Assignments (Teachers & Students)
- Open **Users → Details** (`/admin/users/:userId`) and assign a course code (e.g., `DBMS`, `COA`, `OS`, `ML`).
- For **teachers**, this controls which courses they can upload/delete PDFs in and view activity/analytics for.
- For **students**, if `ENFORCE_COURSE_ENROLLMENT=true` (or once a student has explicit enrollments), they can only query their enrolled courses.

### C. Suspensions & Deactivation
- Always provide a clear **suspension reason** (stored and shown to the user on blocked login/requests).
- Use **Suspend** for temporary holds (optionally with expiry) and **Deactivate** (Delete button / `DELETE /management/users/:id`) to safely disable an account while preserving audit history and records.

### D. Knowledge Base PDF Uploads
- **Format:** Valid, unencrypted PDFs only (verified by extension, MIME type, `%PDF-` header, and PyMuPDF structure).
- **Limits:** Max **25 MB** (`MAX_UPLOAD_SIZE_BYTES`) and **500 pages** (`MAX_PDF_PAGES`).
- **Unit:** Must be between `1` and `50`.
- **Best results:** Native digital PDFs and clean scanned PDFs work best (handwritten notes can degrade OCR unless optional Vision OCR is enabled).
- Uploader ID is stored on each `documents.uploaded_by` record.

### E. External Attendance Policy
- Attendance is **not** tracked or imported inside KOGNIT.
- Teachers verify student attendance externally using the institution's own registers or attendance system.
- When an exception is verified externally, a teacher notifies an Admin or Super Admin, who may apply a reversible **individual quota override** or a **temporary suspension with reason and expiry date** from **Users → Details**.
- Never permanently block a student solely for attendance without human review.

### F. Quotas & Usage Tracking
- Default role limits (requests per minute / per day):
  - `super_admin`: **60 / min**, **1,000 / day**
  - `admin`: **40 / min**, **500 / day**
  - `teacher`: **25 / min**, **300 / day**
  - `student`: **12 / min**, **150 / day**
- Edit role-wide defaults at **Administration → Quotas** (`super_admin` only).
- Override an individual user's quota via `PUT /management/quotas/users/{user_id}` (`admin+`, respecting role hierarchy).
- Usage (requests, approximate tokens, estimated USD cost) is stored daily per user and subject in `usage_records`.

### G. Activity Privacy & Retention
- **Disclosure:** Student activity pages display a disclosure notice reminding staff that access is for educational support.
- **Audited access:** Every view of `/management/activity` writes an `activity.view` entry to `audit_logs`.
- **Retention:** Detailed activity queries are capped by `ACTIVITY_RETENTION_DAYS` (default **30 days**).

---

## 6. Key Environment Variables

| Variable | Default | Purpose |
|---|---|---|
| `ENVIRONMENT` | `development` | Set to `production` to enforce strict secrets, HSTS, fail-closed rate limits, and disable `/docs` |
| `JWT_SECRET_KEY` | dev value | Required `32+` random char secret in production (`openssl rand -hex 32`) |
| `COOKIE_SECURE` | auto | `false` in dev (HTTP localhost), `true` in production (HTTPS) |
| `CORS_ORIGINS` | localhost origins | Explicit comma-separated allowed origins (no `*` in prod) |
| `RATE_LIMIT_FAIL_CLOSED` | auto | `true` in production (`503` if Redis is down) |
| `TRUSTED_PROXIES` | empty | Reverse-proxy IP/CIDR list for safe `X-Forwarded-For` handling |
| `REGISTRATION_MODE` | `open` | `open` \| `approval_required` \| `invite_only` |
| `ALLOWED_EMAIL_DOMAINS` | empty | Optional comma-separated allowed signup domains |
| `ENFORCE_COURSE_ENROLLMENT` | `false` | Strictly require student enrollment before chatting in a course |
| `ACTIVITY_RETENTION_DAYS` | `30` | Max days shown in detailed activity views |

---

## 7. Quick Troubleshooting Commands

```bash
# Check container health and loopback port bindings
docker ps

# Tail backend logs (includes structured AUDIT events)
docker logs -f kognit-backend

# Inspect database users and quotas
docker exec kognit-postgres psql -U kognit_admin -d kognit_db -c "SELECT email, role, account_status FROM users;"

# Run full test suite (regression + security + management)
docker exec kognit-backend uv run --no-sync pytest -v

# Check backend health endpoint
curl -sS http://localhost:8000/health
```

---

## 8. Related Docs
- [RBAC_PERMISSION_MATRIX.md](RBAC_PERMISSION_MATRIX.md) — Compact permission matrix.
- [USER_MANAGEMENT_API.md](USER_MANAGEMENT_API.md) — Complete `/management/*` endpoint reference.
- [USER_MANAGEMENT_DEPLOYMENT.md](USER_MANAGEMENT_DEPLOYMENT.md) — Environment variables & Alembic migration commands.
- [SECURITY_AUDIT.md](SECURITY_AUDIT.md) — Security baseline audit.
- [SECURITY_TEST_REPORT.md](SECURITY_TEST_REPORT.md) — Security verification results.
- [pending_willbe_done_after_deployemnt.md](pending_willbe_done_after_deployemnt.md) — Checklist to complete when deploying off localhost.
