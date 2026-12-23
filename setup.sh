#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

echo "========================================="
echo "  KOGNIT — One-Command Local Setup"
echo "========================================="

if ! command -v docker >/dev/null 2>&1; then
    echo "Error: Docker is not installed. Install Docker Desktop first: https://www.docker.com/products/docker-desktop/"
    exit 1
fi

if ! docker info >/dev/null 2>&1; then
    echo "Error: Docker daemon is not running. Start Docker Desktop and re-run ./setup.sh."
    exit 1
fi

if ! docker compose version >/dev/null 2>&1; then
    echo "Error: 'docker compose' plugin is unavailable. Update Docker Desktop and try again."
    exit 1
fi

# Create .env interactively if it does not exist
if [ ! -f ".env" ]; then
    echo ""
    echo "Creating .env from .env.example..."
    cp .env.example .env

    read -r -p "Enter your GROQ_API_KEY (required for chat answers): " GROQ_KEY
    read -r -p "Enter your TAVILY_API_KEY (optional, press Enter to skip): " TAVILY_KEY
    read -r -p "Enter initial Admin Email [admin@kognit.local]: " ADMIN_MAIL
    ADMIN_MAIL="${ADMIN_MAIL:-admin@kognit.local}"
    read -r -s -p "Enter initial Admin Password (optional, press Enter to skip): " ADMIN_PASS
    echo ""

    if command -v openssl >/dev/null 2>&1; then
        JWT_SECRET="$(openssl rand -hex 32)"
    elif command -v python3 >/dev/null 2>&1; then
        JWT_SECRET="$(python3 -c 'import secrets; print(secrets.token_hex(32))')"
    else
        echo "Error: Neither openssl nor python3 is available to generate a secure JWT_SECRET_KEY."
        exit 1
    fi

    python3 - "$GROQ_KEY" "$TAVILY_KEY" "$ADMIN_MAIL" "$ADMIN_PASS" "$JWT_SECRET" <<'PY'
import sys
from pathlib import Path

groq_key, tavily_key, admin_email, admin_pass, jwt_secret = sys.argv[1:6]
env_path = Path(".env")
lines = env_path.read_text(encoding="utf-8").splitlines()

updates = {
    "GROQ_API_KEY": groq_key,
    "TAVILY_API_KEY": tavily_key,
    "ADMIN_EMAIL": admin_email,
    "ADMIN_PASSWORD": admin_pass,
    "JWT_SECRET_KEY": jwt_secret,
}

seen = set()
new_lines = []
for line in lines:
    stripped = line.strip()
    replaced = False
    for key, val in updates.items():
        if stripped.startswith(f"{key}="):
            new_lines.append(f"{key}={val}")
            seen.add(key)
            replaced = True
            break
    if not replaced:
        new_lines.append(line)

for key, val in updates.items():
    if key not in seen:
        new_lines.append(f"{key}={val}")

env_path.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
PY
    echo "Saved .env successfully."
else
    echo "Found existing .env — keeping current configuration."
fi

echo ""
echo "Building and starting KOGNIT services (Postgres, Redis, Qdrant, Backend, Frontend)..."
echo "Note: First run downloads embedding/reranker models into a Docker volume (~2-5 min)."
docker compose up -d --build

echo ""
echo "Waiting for backend API to become healthy at http://localhost:8000/health ..."
ATTEMPTS=0
MAX_ATTEMPTS=180
until curl -sf http://localhost:8000/health >/dev/null 2>&1; do
    ATTEMPTS=$((ATTEMPTS + 1))
    if [ "$ATTEMPTS" -ge "$MAX_ATTEMPTS" ]; then
        echo ""
        echo "Backend is still starting up. Check progress with: docker logs -f kognit-backend"
        exit 0
    fi
    sleep 5
done

echo ""
echo "========================================="
echo "  KOGNIT is ready!"
echo "========================================="
echo "  Student UI:   http://localhost:5500"
echo "  Admin Panel:  http://localhost:5500/admin.html"
echo "  API Docs:     http://localhost:8000/docs"
echo ""
echo "  Logs:         docker logs -f kognit-backend"
echo "  Stop:         docker compose down"
echo "========================================="
