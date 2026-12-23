# KOGNIT Security Test Report

> **Date:** 2026-12-23  
> **Environment:** Localhost Docker Compose (`ENVIRONMENT=development`, HTTP `localhost:5500` / `localhost:8000`)

---

## 1. Automated Test Suite Results

Command:
```bash
docker exec kognit-backend uv run --no-sync pytest -v
```
Result: **`82 passed, 1 warning in 27.42s`** (exit code `0`)

- **Regression tests (existing):** `65 passed / 65`
  - Includes `test_admin_auth.py`, `test_chat.py`, `test_citations.py`, `test_condenser.py`, `test_crag.py`, `test_failure_recovery.py`, `test_graph.py`, `test_ingestion.py`, `test_rate_limit.py`, `test_sessions.py`, `test_verifier.py`, `test_vision_ocr.py`.
  - Earlier `redis.setex` deprecation warnings are now **resolved**.
- **Security tests (new — `tests/security/`):** `17 passed / 17`
  - `tests/security/test_auth_and_cookies.py` (7 passed): JWT claims (`sub`, `role`, `scope`, `iss`, `aud`, `iat`, `jti`, `exp`), rejection of expired/wrong-issuer/revoked tokens, `HttpOnly`/`SameSite` auth cookies + CSRF cookie, CSRF missing/mismatched/bad-origin rejection, password policy (`<= 72` UTF-8 bytes + letter/number) & bcrypt roundtrip, `require_admin` RBAC enforcement, production startup validation fail-closed checks.
  - `tests/security/test_idor_and_validation.py` (7 passed): `ChatRequest` bounds/regex/role validation, `ConversationRepository.get_or_create` `user_id` scoping (IDOR hijack fix), POSIX + Windows backslash path traversal stripping in `safe_filename`, `is_safe_http_url` & `is_safe_external_url` SSRF/XSS blocking, log sanitization & secret redaction, upload rejection of bad extension/MIME/malformed PDF/invalid visibility, internal field trimming in `list_documents`.
  - `tests/security/test_rate_limit_and_headers.py` (3 passed): Redis-down fail-closed behavior in production mode, per-account login throttling (`429`), live HTTP tests confirming `/documents*` return `401` unauthenticated, security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Cache-Control: no-store`), and untrusted CORS origin rejection.
- **Warning:** 1× pre-existing upstream Starlette/AnyIO deprecation warning (`starlette/testclient.py:53`).

## 2. Live Localhost Verification Results

| Check | Command / Target | Result |
|---|---|---|
| Live `/health` | `GET http://localhost:8000/health` | `200 OK` — `{"status":"healthy","service":"kognit-core","postgres_connected":true,"redis_connected":true,"qdrant_connected":true}` |
| Unauth `GET /documents` | `http://localhost:8000/documents` | `HTTP 401` |
| Unauth `GET /documents/jobs/x` | `http://localhost:8000/documents/jobs/x` | `HTTP 401` |
| Unauth `GET /documents/files/x` | `http://localhost:8000/documents/files/x` | `HTTP 401` |
| Source maps blocked | `http://localhost:5500/assets/nope.js.map` | `HTTP 404` |
| Nginx headers | `curl -sI http://localhost:5500/` | `Server: nginx` (version hidden), `X-Content-Type-Options: nosniff`, `X-Frame-Options: SAMEORIGIN`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy`, `Content-Security-Policy` all present |
| Port isolation | `docker ps` | `kognit-postgres` (`127.0.0.1:5432`), `kognit-redis` (`127.0.0.1:6379`), `kognit-qdrant` (`127.0.0.1:6333-6334`) bound strictly to loopback |
| Frontend Vite build | `docker compose up -d --build frontend` | Succeeded (`vite v6.4.6`, `3396 modules transformed`, `sourcemap: false`) |

## 3. Failures Fixed During Verification
- `test_safe_filename_blocks_path_traversal` initially failed on Windows-style backslash traversal (`..\\..\\evil.exe` on POSIX). Fixed in `app/api/documents.py` by normalizing `\\` → `/` before `Path(...).name`.
- `tests/test_admin_auth.py` initially failed because existing tests call `require_admin(current_user=...)` without `request`. Fixed in `app/api/auth.py` by making `request: Request = None` optional after `current_user`.

## 4. Not Verified Locally (See `pending_willbe_done_after_deployemnt.md`)
- `tests/test_db_integration.py` failed to import `app` when run directly as `python tests/test_db_integration.py` (needs `PYTHONPATH=.`); it was not modified in this pass.
- Production TLS/HTTPS redirect & HSTS, live `kognit_app` RLS enforcement on production Postgres, Admin TOTP MFA (deferred schema change), `frontend/package-lock.json` (`npm ci`), and external security scanners (`bandit`, `semgrep`, `pip-audit`, `npm audit`, `gitleaks`, `trivy` are not installed on the host).
