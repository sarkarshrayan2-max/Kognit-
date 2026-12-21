$ErrorActionPreference = "Stop"

Write-Host "========================================="
Write-Host "  KOGNIT - One-Command Local Setup"
Write-Host "========================================="

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    Write-Error "Docker is not installed. Install Docker Desktop first: https://www.docker.com/products/docker-desktop/"
    exit 1
}

docker info *> $null
if ($LASTEXITCODE -ne 0) {
    Write-Error "Docker daemon is not running. Start Docker Desktop and re-run .\setup.ps1."
    exit 1
}

if (-not (Test-Path ".env")) {
    Write-Host "`nCreating .env from .env.example..."
    Copy-Item ".env.example" ".env"

    $groqKey = Read-Host "Enter your GROQ_API_KEY (required for chat answers)"
    $tavilyKey = Read-Host "Enter your TAVILY_API_KEY (optional, press Enter to skip)"
    $adminEmail = Read-Host "Enter initial Admin Email [admin@kognit.local]"
    if ([string]::IsNullOrWhiteSpace($adminEmail)) { $adminEmail = "admin@kognit.local" }
    $adminPass = Read-Host "Enter initial Admin Password (optional, press Enter to skip)"

    $bytes = New-Object byte[] 32
    [System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    $jwtSecret = -join ($bytes | ForEach-Object { $_.ToString("x2") })

    $content = Get-Content ".env"
    $updates = @{
        "GROQ_API_KEY"   = $groqKey
        "TAVILY_API_KEY" = $tavilyKey
        "ADMIN_EMAIL"    = $adminEmail
        "ADMIN_PASSWORD" = $adminPass
        "JWT_SECRET_KEY" = $jwtSecret
    }

    $newLines = @()
    $seen = @{}
    foreach ($line in $content) {
        $replaced = $false
        foreach ($key in $updates.Keys) {
            if ($line -match "^$key=") {
                $newLines += "$key=$($updates[$key])"
                $seen[$key] = $true
                $replaced = $true
                break
            }
        }
        if (-not $replaced) { $newLines += $line }
    }
    foreach ($key in $updates.Keys) {
        if (-not $seen.ContainsKey($key)) {
            $newLines += "$key=$($updates[$key])"
        }
    }
    Set-Content ".env" $newLines -Encoding UTF8
    Write-Host "Saved .env successfully."
} else {
    Write-Host "Found existing .env - keeping current configuration."
}

Write-Host "`nBuilding and starting KOGNIT services..."
Write-Host "Note: First run downloads embedding/reranker models into a Docker volume (~2-5 min)."
docker compose up -d --build

Write-Host "`nWaiting for backend API at http://localhost:8000/health ..."
$ready = $false
for ($i = 0; $i -lt 180; $i++) {
    try {
        Invoke-WebRequest -Uri "http://localhost:8000/health" -UseBasicParsing -TimeoutSec 3 | Out-Null
        $ready = $true
        break
    } catch {
        Start-Sleep -Seconds 5
    }
}

if (-not $ready) {
    Write-Host "Backend is still starting up. Check progress with: docker logs -f kognit-backend"
    exit 0
}

Write-Host "`n========================================="
Write-Host "  KOGNIT is ready!"
Write-Host "========================================="
Write-Host "  Student UI:   http://localhost:5500"
Write-Host "  Admin Panel:  http://localhost:5500/admin.html"
Write-Host "  API Docs:     http://localhost:8000/docs"
Write-Host ""
Write-Host "  Logs:         docker logs -f kognit-backend"
Write-Host "  Stop:         docker compose down"
Write-Host "========================================="
