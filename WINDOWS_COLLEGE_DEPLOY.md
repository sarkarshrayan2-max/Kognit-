# KOGNIT — Fresh Windows Laptop Deployment Guide (CPU + Cloudflare Tunnel)

This guide assumes the college Windows laptop is completely fresh (**no Git, no WSL2, no Docker installed**). Follow the steps from top to bottom.

---

## 0. Laptop Prep (5 minutes)
1. Plug the laptop into **wall power** and connect via **Ethernet** (if available).
2. **Prevent sleep:**
   - Open **Settings → System → Power & battery → Screen and sleep**.
   - Set **When plugged in, turn off my screen after** → `Never` (or 30 min).
   - Set **When plugged in, put my device to sleep after** → **`Never`**.
3. **Allow closing the lid (optional):**
   - Open **Control Panel → Power Options → Choose what closing the lid does**.
   - Set **When I close the lid (Plugged in)** → **`Do nothing`**.
4. *(Recommended)* Put the laptop in a secure lab/room and turn on **Windows BitLocker** if available.

---

## 1. Install Git, WSL2 & Docker Desktop

Open **PowerShell as Administrator** (Start → type `PowerShell` → right-click → **Run as administrator**) and run:

```powershell
# 1. Install Git for Windows
winget install --id Git.Git -e --source winget

# 2. Enable WSL2 (Windows Subsystem for Linux)
wsl --install

# 3. Install Docker Desktop
winget install --id Docker.DockerDesktop -e --source winget
```

> **If `winget` is missing**, download the installers manually:
> - Git: https://git-scm.com/download/win
> - Docker Desktop: https://www.docker.com/products/docker-desktop/

**Restart the laptop now** (required for WSL2 + Docker Desktop).

After restarting:
1. Open **Docker Desktop** from the Start menu and accept the terms.
2. Wait until the bottom-left indicator says **Engine running**.
3. Go to **Settings (gear icon) → General** and check:
   - ✅ **Start Docker Desktop when you sign in**
   - ✅ **Use the WSL 2 based engine**
4. Click **Apply & Restart**.

*(If Docker complains that virtualization is disabled, restart into BIOS/UEFI and enable **Intel VT-x** or **AMD-V / SVM Mode**.)*

---

## 2. Optional: Limit Docker RAM (Recommended for 8–16 GB Laptops)

To keep Windows responsive, create `%UserProfile%\.wslconfig` in PowerShell:

```powershell
@"
[wsl2]
memory=10GB
processors=4
swap=4GB
"@ | Set-Content "$env:USERPROFILE\.wslconfig"
```
*(If the laptop only has **8 GB RAM**, change `memory=10GB` to `memory=5GB`.)*

---

## 3. Clone KOGNIT & Create `.env.prod`

Open a normal **PowerShell** window and run:

```powershell
cd $HOME\Desktop
git clone https://github.com/sarkarshrayan2-max/Kognit-.git
cd Kognit-
Copy-Item .env.prod.example .env.prod
```

---

## 4. Generate 5 Strong Secrets (PowerShell)

Run this in PowerShell to print 5 cryptographically random 64-character hex secrets:

```powershell
1..5 | ForEach-Object {
  $bytes = New-Object byte[] 32
  [System.Security.Cryptography.RandomNumberGenerator]::Fill($bytes)
  ($bytes | ForEach-Object { $_.ToString("x2") }) -join ""
}
```

Now open `.env.prod` in Notepad:

```powershell
notepad .env.prod
```

Paste the 5 generated values into:
- `POSTGRES_PASSWORD`
- `REDIS_PASSWORD`
- `QDRANT_API_KEY`
- `JWT_SECRET_KEY`
- `MFA_ENCRYPTION_KEY`

Also fill in:
- `GROQ_API_KEY` — your Groq API key
- `TAVILY_API_KEY` — your Tavily API key
- `APP_PUBLIC_URL` — e.g. `https://kognit.your-domain.com` (no trailing slash)
- `CORS_ORIGINS` — exact same URL as `APP_PUBLIC_URL`
- `ADMIN_EMAIL` & `ADMIN_PASSWORD` — your initial Super Admin login

Leave `DENSE_MODEL`, `SPARSE_MODEL`, and `RERANKER_MODEL` as-is (full-precision CPU models). You can quantize later if exam-week load requires it.

---

## 5. Create the Free Cloudflare Tunnel

1. Log in to https://one.dash.cloudflare.com/ (**Cloudflare Zero Trust**).
2. Go to **Networks → Tunnels → Create a tunnel**.
3. Select **Cloudflared**, name it `kognit-college`, and click **Save tunnel**.
4. Copy the **tunnel token** from the install command shown on screen (the long string starting with `eyJ...`).
5. Paste it into `.env.prod` as:
   ```env
   CLOUDFLARE_TUNNEL_TOKEN=eyJ...
   ```
6. Click **Next** and add a **Public Hostname**:
   - **Subdomain / Domain:** e.g. `kognit.your-domain.com`
   - **Service Type:** `HTTP`
   - **URL:** `frontend:80`
7. Click **Save tunnel**. *(You do NOT need to install `cloudflared` on Windows — it runs inside Docker.)*

Save and close `.env.prod`.

---

## 6. Validate & Start KOGNIT

From `Desktop\Kognit-` in PowerShell:

```powershell
docker compose -f docker-compose.prod.yml --env-file .env.prod config --quiet
docker compose -f docker-compose.prod.yml --env-file .env.prod up -d --build
```

The first boot downloads the embedding, BM25, and reranker weights (~3 GB, resumable) into a persistent Docker volume. Follow the logs:

```powershell
docker compose -f docker-compose.prod.yml logs -f backend
```

Wait until you see the API started / healthy message, then press `Ctrl+C`.

---

## 7. Run Database Migrations

```powershell
docker exec -it kognit-backend uv run --no-sync alembic upgrade head
```

---

## 8. Verify Everything Works

1. **Local health check** on the college laptop:
   ```powershell
   curl.exe -sS http://127.0.0.1:8080/api/health
   ```
   Expected: healthy JSON status for `postgres`, `redis`, and `qdrant`.

2. **Public HTTPS check:** Open `https://kognit.your-domain.com/admin` on your phone using **mobile data** (not campus Wi-Fi) and sign in with `ADMIN_EMAIL` and `ADMIN_PASSWORD`.

3. **Check all containers are running:**
   ```powershell
   docker compose -f docker-compose.prod.yml ps
   ```

---

## 9. Set Up Daily Backups (Optional, Recommended)

Create a simple backup script `backup-kognit.ps1` inside `$HOME\Desktop\Kognit-`:

```powershell
$backupDir = "$HOME\kognit-backups"
$date = Get-Date -Format "yyyy-MM-dd"
New-Item -ItemType Directory -Force -Path $backupDir | Out-Null

docker exec kognit-postgres pg_dump -U kognit_admin kognit_db | Out-File -Encoding utf8 "$backupDir\db_$date.sql"
Compress-Archive -Path "$HOME\Desktop\Kognit-\uploads\*" -DestinationPath "$backupDir\uploads_$date.zip" -Force
```

Run it manually anytime or schedule it daily at **3:00 AM** via **Windows Task Scheduler** (`powershell.exe -ExecutionPolicy Bypass -File "C:\Users\<USER>\Desktop\Kognit-\backup-kognit.ps1"`). Sync `$HOME\kognit-backups` to Google Drive or OneDrive.

---

## 10. Updating Later

```powershell
cd $HOME\Desktop\Kognit-
git pull origin main
docker compose -f docker-compose.prod.yml --env-file .env.prod up -d --build
docker exec -it kognit-backend uv run --no-sync alembic upgrade head
```

---

## Common Troubleshooting

| Issue | Fix |
| --- | --- |
| `docker` not recognized | Close and reopen PowerShell after installing Docker Desktop. |
| WSL2 / Virtualization error | Reboot into BIOS and enable **Intel VT-x** / **AMD-V (SVM)**, then run `wsl --update`. |
| First boot takes 10–15 min | Normal — downloading ~3 GB of Hugging Face weights. Run `logs -f backend` to watch progress. |
| `port 8080 already in use` | Edit `127.0.0.1:8080:80` in `docker-compose.prod.yml` to `127.0.0.1:8081:80` and restart. |
| Cloudflare shows `502 Bad Gateway` | Wait for `kognit-backend` and `kognit-frontend` to show `healthy` in `docker compose -f docker-compose.prod.yml ps`, and verify Public Hostname points to `http://frontend:80`. |
| Laptop rebooted | Docker Desktop auto-starts on login and all containers have `restart: unless-stopped`. Enable Windows auto-login only if the laptop is physically locked away. |
