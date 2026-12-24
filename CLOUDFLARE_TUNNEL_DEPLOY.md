# Deploying KOGNIT on a College Desktop (CPU + Cloudflare Tunnel)

Zero monthly hosting cost, no open router ports, automatic HTTPS, and full control over student data.
This setup runs the **full-precision CPU models** (`BAAI/bge-large-en-v1.5`, `Qdrant/bm25`, `BAAI/bge-reranker-large`) first. You can swap to quantized models later if exam-week load requires it.

---

## Minimum PC Requirements
- **CPU:** 4+ cores (x86_64)
- **RAM:** 16 GB recommended (8 GB minimum with swap)
- **Disk:** 40+ GB free SSD (Docker images + ~3 GB Hugging Face cache + uploaded PDFs)
- **Network:** Wired Ethernet (avoid Wi-Fi)
- **OS:** Ubuntu Server 24.04 LTS (recommended) or Windows 11 with Docker Desktop + WSL2

## 1. One-Time PC Prep
1. **BIOS:** Enable **Restore on AC Power Loss** (auto-boots after power cuts).
2. **OS:** Disable sleep/hibernate.
3. **Install Docker** (`docker` + `docker compose` plugin).
4. **Physical security:** Keep the desktop in a locked lab/cabinet and enable full-disk encryption if possible.

## 2. Clone & Configure `.env.prod`
```bash
git clone https://github.com/sarkarshrayan2-max/Kognit-.git
cd Kognit-
cp .env.prod.example .env.prod
```
Generate strong secrets and paste them into `.env.prod`:
```bash
openssl rand -hex 32   # run 5 times for POSTGRES_PASSWORD, REDIS_PASSWORD, QDRANT_API_KEY, JWT_SECRET_KEY, MFA_ENCRYPTION_KEY
```
Fill in `GROQ_API_KEY`, `TAVILY_API_KEY`, `APP_PUBLIC_URL`, `CORS_ORIGINS`, `ADMIN_EMAIL`, and `ADMIN_PASSWORD`.

## 3. Create a Cloudflare Tunnel (Free)
1. Go to **Cloudflare Zero Trust → Networks → Tunnels → Create a tunnel**.
2. Choose **Cloudflared**, name it `kognit-college`.
3. Copy the tunnel token into `CLOUDFLARE_TUNNEL_TOKEN` inside `.env.prod`.
4. Under **Public Hostname**, add:
   - Subdomain / Domain: e.g. `kognit.your-domain.com`
   - Service: `http://frontend:80`
5. Nginx inside `frontend` serves the React app at `/` and proxies `/api/*` directly to `http://backend:8000/*` on the same HTTPS origin.

## 4. Start the Stack
```bash
docker compose -f docker-compose.prod.yml --env-file .env.prod up -d --build
```
The first boot downloads the embedding, BM25, and reranker weights into the `huggingface_cache` volume (~3 GB, resumable). Watch progress with:
```bash
docker compose -f docker-compose.prod.yml logs -f backend
```
Once healthy, run database migrations:
```bash
docker exec -it kognit-backend uv run --no-sync alembic upgrade head
```

## 5. Verify
1. Local check on the college PC:
   ```bash
   curl -sS http://127.0.0.1:8080/api/health
   ```
2. Public check from your phone (on mobile data): open `https://kognit.your-domain.com` and log in at `/admin` with `ADMIN_EMAIL` / `ADMIN_PASSWORD`.

## 6. Daily Backup (Recommended)
Run this via `crontab -e` at 3:00 AM daily:
```bash
mkdir -p ~/kognit-backups
0 3 * * * docker exec kognit-postgres pg_dump -U kognit_admin kognit_db | gzip > ~/kognit-backups/db_$(date +\%F).sql.gz
0 3 * * * tar -czf ~/kognit-backups/uploads_$(date +\%F).tar.gz -C /path/to/Kognit- uploads
```
Sync `~/kognit-backups/` off the PC (Google Drive / department NAS / external drive).

## 7. Updating Later
```bash
git pull origin main
docker compose -f docker-compose.prod.yml --env-file .env.prod up -d --build
docker exec -it kognit-backend uv run --no-sync alembic upgrade head
```

## 8. When You're Ready to Quantize Later
If CPU latency gets slow during exam spikes, you can switch `DENSE_MODEL` / `RERANKER_MODEL` (or introduce ONNX INT8 models in the retrieval layer) and rebuild `backend` without changing Postgres, Redis, or the Cloudflare Tunnel.
