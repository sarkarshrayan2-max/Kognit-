# KOGNIT Deployment Status & Post-Domain Checklist

> **Branch note:** This document tracks what is already deployed and verified on the college Windows laptop (temporary Cloudflare Quick Tunnel) and everything remaining once a permanent custom domain is purchased and connected.
>
> For earlier security-audit deferrals, see also [`pending_willbe_done_after_deployemnt.md`](./pending_willbe_done_after_deployemnt.md).

---

## 1. Current State Summary

- **Mode:** Production stack running on Windows + Docker Desktop + WSL2 (`ENVIRONMENT=production`)
- **Public Access (temporary):** Cloudflare Quick Tunnel (`https://*.trycloudflare.com`, changes if `kognit-cloudflared` restarts/recreates)
- **Local Access:** `http://127.0.0.1:8081` (port `8080` was occupied by an existing Windows process, so `frontend` binds `127.0.0.1:8081:80`)
- **Data Stores:** PostgreSQL 17, Redis 7 (password-protected), Qdrant (API-key-protected) — strictly internal to the Docker network (no host ports exposed)
- **Secrets:** Stored only in `.env.prod` (gitignored). Never commit `.env.prod`, API keys, passwords, JWT secrets, or tunnel tokens.

---

## 2. What Is Already Done

### Infrastructure & Services
- [x] Docker Compose production stack built and running (`docker-compose.prod.yml` with `--env-file .env.prod`):
  - `kognit-postgres` (healthy)
  - `kognit-redis` (healthy, `--appendonly yes`, password required)
  - `kognit-qdrant` (running, API key enabled)
  - `kognit-backend` (healthy, CPU models loaded from persistent volume)
  - `kognit-frontend` (Nginx + React production build on `127.0.0.1:8081->80/tcp`)
  - `kognit-cloudflared` (running in temporary Quick Tunnel HTTPS mode)
- [x] Retrieval & reranker models cached in persistent `huggingface_cache` Docker volume (`Qdrant/bm25`, `BAAI/bge-large-en-v1.5`, `BAAI/bge-reranker-large`) — restarts skip re-downloading.
- [x] `VISION_OCR_ENABLED=true` configured in `.env.prod`.
- [x] Local port conflict resolved by moving frontend host binding from `127.0.0.1:8080:80` to `127.0.0.1:8081:80` in `docker-compose.prod.yml`.
- [x] Named Cloudflare Tunnel token verified (all 4 QUIC connections registered) and stored in `.env.prod` for later use once a domain is active.

### Database & Auth
- [x] All 16 PostgreSQL tables initialized and MFA columns (`mfa_enabled`, `mfa_secret_encrypted`, `mfa_recovery_hashes`) verified.
- [x] Alembic stamped at `0002_admin_mfa (head)` so future `alembic upgrade head` runs cleanly without duplicate-table errors.
- [x] Initial Super Admin account promoted to `role = 'super_admin'`, `account_status = 'active'`, `email_verified = true`, and `.env.prod` switched from `ADMIN_*` to `SUPER_ADMIN_*` keys.
- [x] Production auth/security flags active and verified:
  - `ENVIRONMENT=production` (disables `/docs`, `/redoc`, `/openapi.json`)
  - `COOKIE_SECURE=true`
  - `CSRF_ENABLED=true`
  - `RATE_LIMIT_FAIL_CLOSED=true`
  - Strict `CORS_ORIGINS` & `Origin`/`Referer` validation
  - Single-origin TLS via Cloudflare edge
  - Strong generated `POSTGRES_PASSWORD`, `REDIS_PASSWORD`, `QDRANT_API_KEY`, and `MFA_ENCRYPTION_KEY`

### Bugs Fixed in This Branch
- [x] **Missing Approve / Reactivate controls (`frontend/src/pages/admin/UsersPage.jsx`):**
  - Previously only `account_status === 'suspended'` displayed a **Reactivate** button; `pending_approval` and `deactivated` accounts had no button to activate them.
  - Now renders **Approve** + **Suspend** for `pending_approval`, **Reactivate** for `suspended`/`deactivated`, and **Suspend** for `active`, with distinct status badge colors and accurate `Approved` vs `Reactivated` notices.
  - Clears stale `error` / `notice` banners before mutations.
- [x] **Missing account status controls on User Details (`frontend/src/pages/admin/UserDetailsPage.jsx`):**
  - Added **Approve account**, **Reactivate account**, and **Suspend account** buttons directly on the user details page.
- [x] **Duplicate security headers on `/api/*` (`frontend/nginx.prod.conf`):**
  - Removed the `server`-level `add_header` block so `/api/*` responses inherit only FastAPI's headers (no duplicates, and preserves FastAPI's tailored `Content-Security-Policy: frame-ancestors ...` for `/documents/files/*` PDF previews).
  - Kept the full security header set on static frontend routes (`/` and `/assets/`).
- [x] **Misleading Super Admin comment (`.env.prod.example`):**
  - Clarified that `ADMIN_EMAIL` / `ADMIN_PASSWORD` seeds role `admin`, while `SUPER_ADMIN_EMAIL` / `SUPER_ADMIN_PASSWORD` is required to seed `super_admin`.

### Verified Working
- [x] `/api/health` returns `{"status":"healthy","service":"kognit-core","postgres_connected":true,"redis_connected":true,"qdrant_connected":true}` on both local and HTTPS tunnel URLs.
- [x] `/` and `/admin` return HTTP `200` over HTTPS with single, non-duplicated security headers (`Strict-Transport-Security`, `Content-Security-Policy`, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`).
- [x] `.env.prod` is gitignored and excluded from Git commits.

---

## 3. What Needs to Be Done After Buying a Domain

### Step 1: Add the Domain to Cloudflare
- [ ] Purchase a domain (or claim a free student domain via GitHub Student Developer Pack — e.g., Namecheap `.me`, Name.com, or `.tech`).
- [ ] Add the domain to **Cloudflare** (Free plan is sufficient).
- [ ] If bought outside Cloudflare, replace the registrar's nameservers with the 2 Cloudflare nameservers and wait until Cloudflare shows the zone as **Active**.

### Step 2: Attach a Public Hostname to the Existing Named Tunnel
- [ ] Open **Cloudflare Zero Trust → Networks → Tunnels → your tunnel → Public Hostname**.
- [ ] Add a Public Hostname:
  - **Subdomain / Domain:** e.g. `kognit.<your-domain>` (or apex `<your-domain>`)
  - **Service Type:** `HTTP`
  - **URL:** `frontend:80`
- [ ] Save the hostname. *(No local `cloudflared` install is needed on Windows; it runs in Docker.)*

### Step 3: Switch `docker-compose.prod.yml` Back to Named Tunnel Mode
- [ ] Ensure `CLOUDFLARE_TUNNEL_TOKEN` is populated in `.env.prod` (already saved locally; verify it matches your active tunnel).
- [ ] Update the `cloudflared` service in `docker-compose.prod.yml` from the temporary quick tunnel command back to:
  ```yaml
  command: tunnel --no-autoupdate run --token ${CLOUDFLARE_TUNNEL_TOKEN:?Set CLOUDFLARE_TUNNEL_TOKEN in .env.prod}
  ```
- [ ] Keep `127.0.0.1:8081:80` on `frontend` unless you free Windows port `8080` first.
- [ ] Check whether `docker-compose.prod.yml` should be committed in named-tunnel mode before merging to `main` (so future clones/deployments don't accidentally boot a quick tunnel).

### Step 4: Update `.env.prod` for the Permanent Domain
- [ ] Set exact HTTPS origin (no trailing slash):
  ```env
  APP_PUBLIC_URL=https://kognit.<your-domain>
  CORS_ORIGINS=https://kognit.<your-domain>
  ```
  *(Optionally keep `,http://127.0.0.1:8081` during troubleshooting, then remove it if you want strict public-origin-only access.)*
- [ ] Decide your registration policy:
  - Keep `REGISTRATION_MODE=approval_required` (admins approve students in **Admin Panel → Users**), **or**
  - Switch to `REGISTRATION_MODE=open` (recommended only with `ALLOWED_EMAIL_DOMAINS=gnit.ac.in`).
- [ ] Double-check `TRUSTED_PROXIES` matches your Docker bridge subnet so client IPs / rate limits resolve accurately behind Nginx + Cloudflare (`CF-Connecting-IP`).

### Step 5: Restart Services With Updated Config
Run from the repo root in PowerShell:
```powershell
docker compose -f docker-compose.prod.yml --env-file .env.prod config --quiet
docker compose -f docker-compose.prod.yml --env-file .env.prod up -d --no-deps cloudflared backend
```
- [ ] Check `docker logs kognit-cloudflared` — confirm all 4 QUIC connections register and the ingress config includes your hostname.
- [ ] Check `docker compose -f docker-compose.prod.yml --env-file .env.prod ps` — confirm `backend`, `postgres`, and `redis` are `healthy` and `frontend`, `qdrant`, and `cloudflared` are `Up`.

### Step 6: End-to-End Verification on the Live Domain
- [ ] `https://kognit.<your-domain>/api/health` returns healthy JSON for Postgres, Redis, and Qdrant with no duplicate security headers.
- [ ] Open `https://kognit.<your-domain>` and `/admin` from a **phone on mobile data** (not campus Wi-Fi).
- [ ] Confirm `/docs`, `/redoc`, and `/openapi.json` are disabled (`404`).
- [ ] Test **Super Admin login**, create/invite a teacher, and review audit logs.
- [ ] Test **student self-registration → pending approval → Admin clicks `Approve` → student logs in**.
- [ ] Test **Approve account** and **Suspend / Reactivate account** from both `/admin/users` and `/admin/users/:id`.
- [ ] Upload a text PDF **and** a scanned/handwritten PDF (verify Vision OCR + Qdrant indexing + PDF preview drawer iframe under CSP).
- [ ] Test RAG chat answers, citations, web search fallback (Tavily), and rate-limit headers.
- [ ] Confirm `http://kognit.<your-domain>` redirects to `https://` (`Always Use HTTPS` in Cloudflare SSL/TLS settings).

---

## 4. Post-Launch Security & Operations Checklist

### Secret Rotation (Recommended Before Student Rollout)
- [ ] Rotate any credentials shared in chat/logs during initial setup:
  - `GROQ_API_KEY`
  - `TAVILY_API_KEY`
  - `JWT_SECRET_KEY` (generate fresh 32+ byte random hex)
  - `SUPER_ADMIN_PASSWORD` (set a fresh strong unique password)
  - Regenerate `CLOUDFLARE_TUNNEL_TOKEN` if it was ever pasted in a shared chat or screenshot.
- [ ] Note: changing `POSTGRES_PASSWORD` in `.env.prod` does **not** update an existing Postgres volume automatically — run `ALTER USER` inside Postgres if rotating it later.

### Account & Edge Hardening
- [ ] Enroll **TOTP MFA** for admin / super_admin accounts and set `ADMIN_MFA_REQUIRED=true` in `.env.prod`.
- [ ] Configure **SMTP** (`SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`, `SMTP_USE_TLS=true`) so password resets and invitations send real emails.
- [ ] Turn on **Cloudflare SSL/TLS → Full (strict)** / **Always Use HTTPS** and review basic **WAF / Bot Fight Mode** rules.
- [ ] Evaluate **Cloudflare Turnstile** on `/auth/register` and `/auth/login` if bot signups appear.
- [ ] Apply PostgreSQL **Row-Level Security** (`app/core/rls.sql`) with a non-superuser `kognit_app` role (if moving to strict DB-level isolation).
- [ ] Run a full `gitleaks` history scan and verify no uploaded PDFs or secrets exist in Git history.

### Host Reliability, Disk Space & Backups
- [ ] **Free disk space on `C:`:** It was ~6.8 GB free before builds/pruning; aim for **20–40+ GB free** before heavy PDF uploads, DB growth, and image rebuilds.
- [ ] **Windows power settings:** Plugged-in sleep = `Never`, lid close (plugged in) = `Do nothing`, use wired Ethernet, enable BitLocker if available.
- [ ] **Docker Desktop:** Enable **Start Docker Desktop when you sign in** and WSL2 engine; optionally set `%UserProfile%\.wslconfig` RAM cap (`memory=10GB` on 16 GB RAM, `memory=5GB` on 8 GB RAM).
- [ ] **Daily automated backups** (Windows Task Scheduler at 3:00 AM) saving both `pg_dump` and `uploads/` to an off-laptop location (OneDrive / Google Drive / NAS), and test restoring once.
- [ ] **Cloudflare health monitoring / uptime alert:** Set up a free uptime monitor hitting `https://kognit.<your-domain>/api/health` so you get alerted if the college laptop goes offline or loses power.

### Deferred / Optional Technical Items
- [ ] **Qdrant version mismatch (non-fatal warning):** `qdrant_client 1.19.0` warns against server `1.21.0`. Align versions carefully in a planned upgrade (back up `qdrant_data` first).
- [ ] **Malware scanning:** Add ClamAV sidecar if non-admin/untrusted users ever gain file upload access.
- [ ] **Persistent ingestion job store:** Move in-memory `INGESTION_JOBS` to Redis/PostgreSQL before scaling beyond 1 backend worker.
- [ ] **Argon2id migration:** Optional upgrade from `bcrypt` with transparent rehash on login.
- [ ] **Quantized CPU models:** Only needed later if CPU latency spikes during exam week (keep `BAAI/bge-large-en-v1.5` + `BAAI/bge-reranker-large` for best accuracy while latency is acceptable).
- [ ] **Git hygiene:** Merge this branch's UI & nginx fixes into `college_build` / `main` via PR (remembering to restore named-tunnel mode in `docker-compose.prod.yml` once the domain is ready).

---

## 5. Quick Command Reference

```powershell
# Stop all services cleanly (preserves DB, uploads, and cached ML models)
docker compose -f docker-compose.prod.yml --env-file .env.prod stop

# Start all services again (fast; skips model downloads)
docker compose -f docker-compose.prod.yml --env-file .env.prod up -d

# Check container status
docker compose -f docker-compose.prod.yml --env-file .env.prod ps

# Follow backend / tunnel logs
docker logs -f kognit-backend
docker logs -f kognit-cloudflared

# Recreate backend after editing .env.prod (reuses cached ML models)
docker compose -f docker-compose.prod.yml --env-file .env.prod up -d --no-deps backend

# Rebuild frontend only (does not reset backend or tunnel)
docker compose -f docker-compose.prod.yml --env-file .env.prod up -d --build --no-deps frontend

# Run future database migrations
docker exec kognit-backend uv run --no-sync alembic upgrade head

# Check disk usage / prune unused build cache
docker system df
docker builder prune -af
```
