# KOGNIT Security Audit (Phase 1 — Baseline)

> **Scope:** Audit-only baseline per `KOGNIT_Security_Master_Prompt.md`. No application code was modified in this phase.  
> **Date:** 2026-12-23  
> **Git baseline:** `main` (clean except untracked `KOGNIT_Security_Master_Prompt.md`)

---

## 1. Architecture Summary

KOGNIT is an academic RAG assistant with:
- **Backend:** FastAPI (`app/main.py`), LangGraph workflow (`app/graph/workflow.py`), SQLAlchemy + PostgreSQL 17, Redis 7, Qdrant, Groq LLM API (`qwen/qwen3.8-27b`), Tavily restricted web search, local embedding/reranking (`BAAI/bge-large-en-v1.5`, `Qdrant/bm25`, `BAAI/bge-reranker-large`).
- **Frontend:** React 18 + Vite 6 + Tailwind v4 SPA (`frontend/`), served by Nginx (`nginx:alpine`).
- **Infrastructure:** Docker Compose (`docker-compose.yml`) with 5 services: `postgres`, `redis`, `qdrant`, `backend`, `frontend`.
- **Protected RAG files (not to be modified without approval):** `app/services/retrieval/{dense,sparse,fusion,reranker}.py`, `evaluation/baselines/baseline_v1/`.

---

## 2. Verification of Previously Reported Findings

| # | Area | Reported Finding | Status | Evidence |
|---|---|---|---|---|
| 1 | Database | Hardcoded PostgreSQL credentials in `docker-compose.yml` | **CONFIRMED** | `docker-compose.yml:6-9` (`POSTGRES_USER: kognit_admin`, `POSTGRES_PASSWORD: kognit_password`); `app/core/config.py:19-20` defaults match. |
| 2 | JWT | Default JWT secret in `app/core/config.py` | **CONFIRMED** | `app/core/config.py:25` (`jwt_secret_key: str = "CHANGE_THIS_IN_PRODUCTION"`). No startup validation. |
| 3 | Frontend tokens | Student & admin JWTs stored in `localStorage` | **CONFIRMED** | `frontend/src/lib/api.js:3-14` (`kognit_token`, `kognit_admin_token`). |
| 4 | API transport | Frontend defaults to HTTP localhost | **CONFIRMED** | `frontend/src/lib/api.js:1` (`import.meta.env.VITE_API_BASE \|\| 'http://localhost:8000'`). |
| 5 | Cookies | Auth uses bearer tokens, not HttpOnly cookies | **CONFIRMED** | `app/api/auth.py:25` (`HTTPBearer()`); `frontend/src/lib/api.js:19` sets `Authorization: Bearer`. |
| 6 | Docker | PostgreSQL, Redis, Qdrant ports exposed | **CONFIRMED** | `docker-compose.yml:10-11,22-23,33-35` bind `5432`, `6379`, `6333`, `6334` to `0.0.0.0`. |
| 7 | Nginx | No visible security headers | **CONFIRMED** | `frontend/nginx.conf:1-15` sets only `Cache-Control` on `/assets/`; live `curl -sI http://localhost:5500/` returns `Server: nginx/1.31.11` and zero security headers. |
| 8 | HTTPS | No visible production TLS enforcement | **CONFIRMED** | No TLS termination, HTTP→HTTPS redirect, or HSTS in `frontend/nginx.conf` or `app/main.py`. |
| 9 | Dependencies | Frontend Docker build uses `npm install`; deps unaudited | **CONFIRMED** | `frontend/Dockerfile:4-5` runs `npm install --no-audit --no-fund`; no `frontend/package-lock.json` present. |
| 10 | RLS | No visible PostgreSQL Row-Level Security | **CONFIRMED** | `app/core/database.py` creates tables with `Base.metadata.create_all` using `kognit_admin`; no RLS policies exist. |

---

## 3. Existing Protections (Confirmed — Must Preserve)

- **Password hashing:** `bcrypt` via `hash_password` / `verify_password` in `app/api/auth.py:28-55`.
- **Auth & RBAC dependencies:** `get_current_user` and `require_admin` in `app/api/auth.py:76-123`.
- **Admin protection on write endpoints:** `POST /documents/upload`, `DELETE /documents`, `PATCH /documents/{document_id}/course`, `POST /courses` all require `require_admin`.
- **Chat session ownership scoping:** `GET /chat/sessions`, `GET /chat/session/{session_id}`, `DELETE /chat/session/{session_id}`, and `chat_persistence.get_or_create_conversation` filter by `Conversation.user_id == current_user.id`.
- **Rate limiting (partial):** Atomic Lua-script fixed-window Redis rate limiter in `app/core/rate_limit.py` applied to `/auth/login`, `/auth/register`, and `/chat/stream` (minute + daily per user). Trusted proxy IP parsing implemented.
- **Upload path safeguards:** `safe_filename()` and `resolve_stored_pdf()` in `app/api/documents.py:55-92` prevent path traversal on upload and download. PDF magic-byte check (`%PDF`) and 25 MB limit exist.
- **Mermaid strict mode:** `frontend/src/components/MermaidDiagram.jsx:18` sets `securityLevel: 'strict'` and `suppressErrorRendering: true`.
- **Prompt injection instruction:** `app/services/llm/prompts.py:224-226` instructs the LLM to treat `<reference_material>` as untrusted evidence.
- **`.env` not tracked in Git:** Verified via `git ls-files` and `git log --all --stat -- .env` (empty).
- **Parameterized SQL:** Only raw `text()` call in the codebase is a static DDL `ALTER TABLE users ADD COLUMN IF NOT EXISTS role ...` in `app/core/database.py:79`.

---

## 4. Security Findings (Rated)

### CRITICAL

| ID | Finding | Location | Impact |
|---|---|---|---|
| C1 | **Hardcoded default JWT secret & no startup validation** | `app/core/config.py:25` | Forgery of arbitrary student/admin JWTs if `JWT_SECRET_KEY` is unset or default in production. |
| C2 | **Hardcoded database credentials & unauthenticated Redis/Qdrant** | `docker-compose.yml:6-35`, `app/core/config.py:19-24` | Full database, session, and vector store compromise on exposed hosts. |
| C3 | **Exposed internal data store ports** | `docker-compose.yml:10-11,22-23,33-35` | PostgreSQL (`5432`), Redis (`6379`), and Qdrant (`6333`/`6334`) reachable externally on `0.0.0.0`. |
| C4 | **No PostgreSQL Row-Level Security (RLS) & app connects as DB admin/owner** | `app/core/database.py:26-44,79` | Any query bug or missing `user_id` filter exposes all users' conversations, messages, and memories. |
| C5 | **Session hijack / IDOR bug in `ConversationRepository.get_or_create`** | `app/services/database/repositories.py:80-105` | Looks up `Conversation.session_id` **without `user_id`** and **overwrites `conversation.user_id = user_id`**. Currently unused by `app/api/chat.py`, but a latent critical bug if called. |

### HIGH

| ID | Finding | Location | Impact |
|---|---|---|---|
| H1 | **JWTs stored in `localStorage` & bearer-only auth** | `frontend/src/lib/api.js:3-20`, `app/api/auth.py:25` | Any XSS grants persistent account/admin takeover; no HttpOnly/Secure/SameSite cookie protection. |
| H2 | **No CSRF protection** | `app/main.py`, `app/api/*.py` | Required once cookie auth is introduced; state-changing endpoints lack Origin/Referer & CSRF token validation. |
| H3 | **Unauthenticated document listing, download, and job status endpoints** | `app/api/documents.py:390,411,488` | `GET /documents`, `GET /documents/jobs/{job_id}`, and `GET /documents/files/{document_id}` require no authentication. Leaks internal filenames, hashes, metadata, ingestion status, and PDFs. |
| H4 | **JWT lacks `iss`, `aud`, `iat`, `jti` claims and server-side revocation / logout** | `app/api/auth.py:58-109` | Stolen tokens remain valid for 24 hours; logout is client-side only. |
| H5 | **No administrator MFA (TOTP)** | `app/api/auth.py`, `app/models/user.py` | Compromised admin password grants full document/course control. |
| H6 | **Rate limiter fails open on Redis error & missing limits on sensitive endpoints** | `app/core/rate_limit.py:111-120`, `app/api/documents.py`, `app/api/auth.py` | Redis outage disables brute-force and chat protection. No per-account login throttling; no rate limits on upload, download, delete, or course creation. |
| H7 | **Overly permissive CORS configuration** | `app/main.py:42-67` | `allow_headers=["*"]`, `expose_headers=["*"]` with `allow_credentials=True`, hardcoded localhost origins, no env-driven production origins. Also `PATCH` is missing from `allow_methods` (breaking `PATCH /documents/{id}/course`). |
| H8 | **Client-supplied `history` accepted on `/chat/stream`** | `app/api/chat.py:92-100` | When server history is empty, attacker can inject arbitrary `role`/`content` messages (prompt injection / spoofing). |
| H9 | **No security headers or TLS enforcement** | `frontend/nginx.conf`, `app/main.py` | Missing HSTS, CSP, `X-Content-Type-Options`, `frame-ancestors`, `Referrer-Policy`, `Permissions-Policy`, `no-store` on sensitive responses. `Server: nginx/1.31.11` version leaked. |
| H10 | **No explicit `url` scheme validation on rendered web citation links** | `app/services/search/restricted_web.py:128-160`, `frontend/src/components/CitationChips.jsx:19-25` | Defense-in-depth gap: `javascript:` or non-HTTPS URLs from external sources or tampered metadata are not filtered before rendering in `href`. |

### MEDIUM

| ID | Finding | Location | Impact |
|---|---|---|---|
| M1 | **Missing input validation bounds in schemas and forms** | `app/schemas/chat.py:1-15`, `app/api/documents.py:255-261` | `ChatRequest.query`, `course_code`, `session_id`, `history`, `top_k` have no length/range limits; `upload_document` allows arbitrary `visibility` and unbounded `unit`. |
| M2 | **Full upload buffered in memory before size check** | `app/api/documents.py:293-305` | `await file.read()` reads unbounded body before checking `MAX_UPLOAD_SIZE`, enabling DoS via large uploads. |
| M3 | **No MIME/PDF structure validation beyond `%PDF` prefix** | `app/api/documents.py:307-311` | Polyglot or malformed files starting with `%PDF` pass upload check and reach PyMuPDF. |
| M4 | **Internal exception details returned in HTTP responses** | `app/api/documents.py:362,621,646` | Returns raw `str(exc)` (paths, DB/Qdrant errors) to clients. |
| M5 | **No password policy & bcrypt >72-byte crash on registration** | `app/schemas/auth.py:7-11`, `app/api/auth.py:32-35` | `RegisterRequest` allows 128 chars while `hash_password()` raises unhandled `ValueError` (>72 bytes → HTTP 500). No complexity rules. |
| M6 | **Empty guardrails, security, logging, and document schema modules** | `app/core/{security,logging}.py`, `app/services/guardrails/{input,output,retrieval}.py`, `app/schemas/documents.py` | No centralized security logging/audit trail, no log-injection protection, no explicit document response schemas. |
| M7 | **Unpinned frontend build (`npm install`) & no `package-lock.json`** | `frontend/Dockerfile:4-5` | Non-reproducible builds and supply-chain risk. |
| M8 | **Backend container runs as root & copies `tests/` into image** | `Dockerfile:17-22` | Larger blast radius and unnecessary dev/test code in production image. |
| M9 | **No automated security audit trail** | `app/api/{auth,documents,courses,chat}.py` | Failed logins, role-protected actions, uploads, and deletions are not recorded in a structured audit log. |
| M10 | **In-memory `INGESTION_JOBS` dict unbounded** | `app/api/documents.py:52` | Memory growth over time; lost on restart; not scoped to admin/owner. |
| M11 | **Deprecated `redis.setex` & `MemoryRepository.save` attribute bug** | `app/services/session/manager.py:156`, `app/services/database/repositories.py:165,178` | Pre-existing warnings/bugs (`metadata` vs `memory_metadata`). |
| M12 | **PDFs tracked in Git (`uploads/`, `storage/uploads/`)** | `git ls-files` | `.gitignore` has `uploads/`, but 7 PDFs in `uploads/` and 2 in `storage/uploads/` are already tracked in Git. |

### LOW / INFORMATIONAL

| ID | Finding | Location | Impact |
|---|---|---|---|
| L1 | **`/health` hardcodes `"qdrant_connected": True`** | `app/main.py:80-85` | Does not actually verify PostgreSQL, Redis, or Qdrant connectivity. |
| L2 | **Responses expose `stored_filename`, `content_hash`, `qdrant_collection`, `user_id`** | `app/api/documents.py:424-466`, `app/api/chat.py:706` | Unnecessary internal metadata returned to clients. |
| L3 | **No `response_model` on most endpoints** | `app/api/{chat,courses,documents}.py` | Risk of accidental field leakage on future edits. |
| L4 | **`setup.sh` sets `JWT_SECRET_KEY` fallback to `date +%s%N`** | `setup.sh:40-44` | Predictable secret if both `openssl` and `python3` are missing. |
| L5 | **`init_db()` auto-promotes existing user if `ADMIN_EMAIL` matches** | `app/core/database.py:120-125` | Convenient for bootstrap, but risky if env var is misconfigured in production. |
| L6 | **Missing CI/CD security scanning workflow** | Repo root | No `.github/workflows/` running Bandit, Semgrep, pip-audit, npm audit, Gitleaks, or Trivy. |

---

## 5. Baseline Verification Results

### Backend Test Suite
Command: `docker exec kognit-backend uv run --no-sync pytest -v`
- **Result:** `65 passed, 2 warnings in 9.09s` (exit code 0)
- **Warnings:** 2× `DeprecationWarning: Call to deprecated setex` in `app/services/session/manager.py:156`.

### Live HTTP Header Check
Command: `curl -sI http://localhost:5500/`
- **Result:** HTTP `200 OK`, `Server: nginx/1.31.11`, no security headers present.

### Health Endpoint Check
Command: `curl -sS http://localhost:8000/health`
- **Result:** `{"status":"healthy","service":"kognit-core","qdrant_connected":true}`

### Frontend Build & Security Scanners
- **Frontend build on host:** Not runnable directly on host (`node`/`npm` not installed on host PATH). Frontend container (`kognit-frontend`) is currently running and serving the built app.
- **Security scanners on host:** `bandit`, `semgrep`, `pip-audit`, `osv-scanner`, `gitleaks`, `trivy` are not installed on host PATH (unverified in Phase 1).
- **Git secret history:** `.env` was never committed (`git log --all --stat -- .env` is empty). Full content secret scan (e.g., Gitleaks) was not run yet.

---

## 6. Proposed Phased Implementation Plan

### Phase 2 — Backend Hardening
- Enforce required `JWT_SECRET_KEY`, DB/Redis/Qdrant credentials in production via startup validation (`app/core/config.py`).
- Harden JWT (`iss`, `aud`, `iat`, `jti`, token revocation via Redis blacklist, `POST /auth/logout`).
- Fix password policy (`<= 72` UTF-8 bytes validated in schema + strength rules).
- Add admin MFA (TOTP enrollment, verification, recovery codes, encrypted secret, replay prevention, rate limits) — *pending approval of schema change*.
- Add authentication & rate limits to document endpoints (`GET /documents`, `GET /documents/jobs/{job_id}`, `GET /documents/files/{document_id}` — or confirm public/authenticated policy for student PDF previews).
- Add per-account login throttling, fail-closed option for Redis rate limiter in production, and rate limits for uploads/downloads/admin endpoints.
- Fix `ConversationRepository.get_or_create` IDOR bug and `MemoryRepository.save` attribute bug.
- Remove client-supplied `history` override in `app/api/chat.py`.
- Add strict input validation (`app/schemas/chat.py`, `app/schemas/documents.py`, `app/api/documents.py` streaming size check, PDF structure validation via PyMuPDF, visibility allowlist, `unit` bounds).
- Sanitize error responses (no raw `str(exc)` leakage) and add structured security audit logging (`app/core/logging.py`).
- Implement URL scheme validation (`https://` only) in `app/services/search/restricted_web.py`.
- Design and apply PostgreSQL RLS migration + non-superuser app role (`set_config(..., true)` per transaction) — *pending approval of schema/DB role change*.
- Write backend security tests under `tests/security/`.

### Phase 3 — Frontend Hardening (Shipped Together with Cookie Auth)
- Migrate student and admin auth from `localStorage` bearer tokens to `HttpOnly`, `SameSite`, `Secure` (prod) cookies + CSRF protection (double-submit token + Origin/Referer validation).
- Remove `localStorage` token storage from `frontend/src/lib/api.js`, `AuthPage.jsx`, `StudentPage.jsx`, `AdminPage.jsx`.
- Add safe URL sanitization in `CitationChips.jsx` and `PdfDrawer.jsx` (allow only `https:`/`http:` or relative API URLs; handle cookie-authenticated PDF preview).
- Disable production source maps in `frontend/vite.config.js`.
- Update frontend build and verify in Docker.

### Phase 4 — Infrastructure Hardening
- Move all credentials out of `docker-compose.yml` to `.env` (with placeholders in `.env.example`), enable Redis `--requirepass` and Qdrant API key.
- Bind `postgres`, `redis`, `qdrant` to `127.0.0.1` (or internal Docker network only, no host port exposure in prod compose).
- Harden `frontend/nginx.conf` with `server_tokens off`, HSTS (prod TLS note), CSP (compatible with React, KaTeX, Mermaid), `X-Content-Type-Options: nosniff`, `Referrer-Policy`, `Permissions-Policy`, `frame-ancestors 'self'`, `no-store` for API/sensitive responses.
- Harden `Dockerfile` (non-root user, drop `tests/` in production stage) and `frontend/Dockerfile` (generate `package-lock.json` and use `npm ci`).
- Update `setup.sh` / `setup.ps1` to remove weak fallback secret generation.
- Fix `.gitignore` tracking note for `uploads/` and `storage/uploads/`.
- Add `SECURITY_DEPLOYMENT_GUIDE.md` and repeatable security scan script/workflow.

### Phase 5 — Verification & Security Tests
- Complete `tests/security/` suite covering requirements 1–40 (two students + one admin).
- Run regression suite (`pytest`), real PostgreSQL RLS test, frontend production build, and available static/dependency/secret scans.
- Produce `SECURITY_TEST_REPORT.md`.

### Phase 6 — Final Audit & Reports
- Produce `SECURITY_IMPLEMENTATION_REPORT.md` and final checklist for requirements 1–40.

---

## 7. Open Decisions Needed Before Phase 2

1. **Auth contract change (Cookies + CSRF):** Confirm switching from `Authorization: Bearer` (`localStorage`) to `HttpOnly` cookies + CSRF token across backend & frontend simultaneously (Phase 2/3 together).
2. **Schema & Admin MFA:** Confirm adding MFA columns/table to PostgreSQL (TOTP secret encrypted at rest, hashed recovery codes, replay tracking) for mandatory admin MFA.
3. **PostgreSQL RLS & app DB role:** Confirm creating a non-superuser, non-owner app DB role (e.g., `kognit_app`) with RLS policies on `conversations`, `messages`, `long_term_memories`, and `users` (without breaking existing Docker volume data — documented migration script).
4. **Student access to `/documents` & `/documents/files/{id}`:** Should `GET /documents` and `GET /documents/files/{id}` require any authenticated user (`get_current_user`), while `GET /documents/jobs/{job_id}` requires `require_admin`? (Recommended: yes.)
5. **Rate limiter Redis-failure behavior:** Confirm **fail-closed (`503`)** when `ENVIRONMENT=production` and Redis is unreachable, while keeping explicit **fail-open** allowed only in `ENVIRONMENT=development` (or configurable).
6. **Password hashing algorithm:** Keep `bcrypt` (with strict `<= 72` byte validation and strength rules) or migrate to `Argon2id` (new dependency `argon2-cffi` with transparent rehash on login)?
7. **Tracked PDFs in Git (`uploads/`, `storage/uploads/`):** Leave Git history untouched for now (only untrack going forward if desired)?
