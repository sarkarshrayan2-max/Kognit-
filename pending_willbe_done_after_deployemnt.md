# Pending Security Items (To Be Done After Deployment)

This file lists security controls from `KOGNIT_Security_Master_Prompt.md` that **cannot be completed or fully verified on `localhost` HTTP development** and must be completed during/after production deployment.

---

## 1. TLS / HTTPS & HSTS (Requirements 35, 36)
- Terminate TLS (HTTPS) at the production reverse proxy / ingress (e.g., Caddy, Nginx + Let's Encrypt, or Cloudflare).
- Configure automatic HTTP → HTTPS `301` redirect.
- Enable `Strict-Transport-Security: max-age=31536000; includeSubDomains` **only after** HTTPS is confirmed working on the live domain.
- Set `ENVIRONMENT=production` so FastAPI enables HSTS and disables `/docs`, `/redoc`, and `/openapi.json`.
- Update `frontend/nginx.conf` CSP `connect-src` and `frame-src` to remove `http://localhost:8000` / `http://127.0.0.1:8000` and allow only the production API origin (or `'self'` if proxied on the same origin).

## 2. Production Secrets & Credential Rotation (Requirements 12, 13, 15, 22)
- Generate and inject strong, unique production secrets (never reuse local `.env` values):
  - `JWT_SECRET_KEY` (minimum 32 random bytes: `openssl rand -hex 32`)
  - `POSTGRES_PASSWORD` (strong password; remember changing it in Compose does **not** update an already-initialized Postgres volume — run `ALTER USER` manually if reusing a volume)
  - `REDIS_PASSWORD` (enable `--requirepass` in production Redis)
  - `QDRANT_API_KEY` (enable API key auth in production Qdrant)
  - Rotate `GROQ_API_KEY`, `TAVILY_API_KEY`, and `HF_TOKEN` if they were ever shared or used in untrusted environments.
- Set `COOKIE_SECURE=true` (automatic when `ENVIRONMENT=production`) and `COOKIE_DOMAIN` if frontend and API share a parent domain.
- Set `CORS_ORIGINS` strictly to your deployed HTTPS frontend origin(s).
- Set `TRUSTED_PROXIES` strictly to your reverse proxy / load balancer IP or CIDR so `X-Forwarded-For` cannot be spoofed.
- Set `RATE_LIMIT_FAIL_CLOSED=true` (automatic when `ENVIRONMENT=production`).

## 3. Production Data Store Hardening & Network Isolation (Requirements 6, 11, 23)
- Remove **all** host port mappings for `postgres` (`5432`), `redis` (`6379`), and `qdrant` (`6333`/`6334`) in production Compose — keep them on an internal Docker network only.
- Apply `app/core/rls.sql` against production PostgreSQL, set a strong password on the non-superuser `kognit_app` role, and switch the backend DB connection to `kognit_app`.
- Enable TLS/private networking to managed data stores if hosted outside the single VM.
- Configure automated daily `pg_dump` backups and test restore recovery.

## 4. Production Docker & Supply-Chain Hardening (Requirements 20, 37)
- Generate and commit `frontend/package-lock.json` (run `npm install --package-lock-only` on a machine with Node) and switch `frontend/Dockerfile` from `npm install` to `npm ci`.
- Switch backend `Dockerfile` to a non-root user and stop copying `tests/` into the production image (mount a writable HF cache directory owned by that user).
- Add a `.github/workflows/security.yml` CI pipeline running:
  - `bandit`, `semgrep`
  - `pip-audit`, `osv-scanner`
  - `npm audit`
  - `gitleaks` (full Git history secret scan)
  - `trivy` (container image scan)
- Run a full `gitleaks` scan on Git history and decide whether to untrack `uploads/*.pdf` and `storage/uploads/*.pdf` (removing from tracking does not rewrite history unless explicitly planned).

## 5. Deferred Feature Decisions (Requirements 8, 9, 29)
- **Admin TOTP MFA (Req. 9):** Not implemented in this local pass because it requires a database schema migration and enrollment/recovery UI workflow. Implement before exposing `/admin` publicly.
- **Argon2id password migration (Req. 8):** Currently hardened with `bcrypt` (`<= 72` UTF-8 bytes + letter/number policy). Optionally migrate to `argon2-cffi` with transparent rehash on login.
- **Bot protection (Req. 29):** Evaluate Cloudflare Turnstile on `/auth/register` and `/auth/login` if abuse appears after public launch.
- **Malware scanning on uploads (Req. 4):** Evaluate ClamAV sidecar if untrusted users ever gain upload access (currently admin-only).
- **Persistent job store (Req. 39):** Replace in-memory `INGESTION_JOBS` dict with Redis/PostgreSQL if scaling beyond 1 backend worker.
