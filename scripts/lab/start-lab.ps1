<#
.SYNOPSIS
  TerraNexus AI — One-Click Windows Laboratory Startup Script
.DESCRIPTION
  Starts FastAPI backend (port 8000), Next.js frontend (port 3000), optional local Mosquitto MQTT broker,
  and optional ESP32-CAM snapshot relay, then performs health checks and prints the LAN URL.
#>
param(
    [string]$CamIp = "",
    [switch]$WithMosquitto
)

$ErrorActionPreference = "Stop"
$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$PidDir = Join-Path $RepoRoot ".lab-pids"
New-Item -ItemType Directory -Force -Path $PidDir | Out-Null

Write-Host "=== TerraNexus AI Laboratory Startup ===" -ForegroundColor Green

# 1. Ensure .env exists (never overwrites existing .env)
$EnvFile = Join-Path $RepoRoot ".env"
if (-not (Test-Path $EnvFile)) {
    Copy-Item (Join-Path $RepoRoot ".env.example") $EnvFile
    Write-Host "[INFO] Created .env from .env.example. Auto-generated lab credentials will be saved to backend\.terranexus-lab-secrets.env on first boot." -ForegroundColor Yellow
}

# Load .env into current process
Get-Content $EnvFile | ForEach-Object {
    if ($_ -match '^\s*([^#][^=]+)=(.*)$') {
        [Environment]::SetEnvironmentVariable($matches[1].Trim(), $matches[2].Trim(), "Process")
    }
}

# 2. Optional Mosquitto MQTT Broker (Docker or native)
if ($WithMosquitto) {
    if (Get-Command docker -ErrorAction SilentlyContinue) {
        Write-Host "[INFO] Starting Mosquitto MQTT via Docker Compose..." -ForegroundColor Cyan
        Push-Location $RepoRoot
        docker compose --profile full up -d mosquitto
        Pop-Location
    } elseif (Get-Command mosquitto -ErrorAction SilentlyContinue) {
        Write-Host "[INFO] Starting native Mosquitto on port 1883..." -ForegroundColor Cyan
        $m = Start-Process -FilePath "mosquitto" -ArgumentList "-p","1883" -PassThru -WindowStyle Minimized
        $m.Id | Out-File (Join-Path $PidDir "mosquitto.pid")
    } else {
        Write-Host "[WARN] Neither Docker nor mosquitto found. Physical MQTT requires Mosquitto on port 1883 (HTTP command queue still works)." -ForegroundColor Yellow
    }
}

# 3. Start FastAPI Backend
$BackendDir = Join-Path $RepoRoot "backend"
$VenvPy = Join-Path $BackendDir ".venv\Scripts\python.exe"
if (-not (Test-Path $VenvPy)) {
    Write-Host "[INFO] Creating Python virtual environment and installing backend dependencies..." -ForegroundColor Cyan
    python -m venv (Join-Path $BackendDir ".venv")
    & $VenvPy -m pip install -r (Join-Path $BackendDir "requirements.txt")
}

Write-Host "[INFO] Starting FastAPI backend on http://0.0.0.0:8000 ..." -ForegroundColor Cyan
$be = Start-Process -FilePath $VenvPy -ArgumentList "-m","uvicorn","app.main:app","--host","0.0.0.0","--port","8000" -WorkingDirectory $BackendDir -PassThru -WindowStyle Minimized
$be.Id | Out-File (Join-Path $PidDir "backend.pid")

# 4. Start Next.js Frontend
$FrontendDir = Join-Path $RepoRoot "frontend"
if (-not (Test-Path (Join-Path $FrontendDir "node_modules"))) {
    Write-Host "[INFO] Installing frontend npm dependencies..." -ForegroundColor Cyan
    Push-Location $FrontendDir
    npm install
    Pop-Location
}
if (-not (Test-Path (Join-Path $FrontendDir ".next"))) {
    Write-Host "[INFO] Building Next.js production bundle..." -ForegroundColor Cyan
    Push-Location $FrontendDir
    npm run build
    Pop-Location
}

Write-Host "[INFO] Starting Next.js frontend on http://0.0.0.0:3000 ..." -ForegroundColor Cyan
$fe = Start-Process -FilePath "cmd.exe" -ArgumentList "/c","npm run start -- -H 0.0.0.0 -p 3000" -WorkingDirectory $FrontendDir -PassThru -WindowStyle Minimized
$fe.Id | Out-File (Join-Path $PidDir "frontend.pid")

# 5. Optional ESP32-CAM local snapshot relay
if ($CamIp -ne "") {
    Write-Host "[INFO] Starting ESP32-CAM local snapshot relay from http://$CamIp/capture ..." -ForegroundColor Cyan
    $devToken = [Environment]::GetEnvironmentVariable("ROBOT_DEVICE_TOKEN", "Process")
    $relayScript = @"
while (`$true) {
  try {
    Invoke-WebRequest -Uri 'http://$CamIp/capture' -OutFile "`$env:TEMP\terrascout_frame.jpg" -TimeoutSec 3 -UseBasicParsing
    curl.exe -sS --max-time 3 -H "X-TerraScout-Device-Token: $devToken" -F "file=@`$env:TEMP\terrascout_frame.jpg" http://127.0.0.1:8000/api/robot/physical/camera/ingest | Out-Null
  } catch {}
  Start-Sleep -Seconds 2
}
"@
    $cam = Start-Process -FilePath "powershell.exe" -ArgumentList "-NoProfile","-Command",$relayScript -PassThru -WindowStyle Minimized
    $cam.Id | Out-File (Join-Path $PidDir "camera_relay.pid")
}

# 6. Health Checks
Start-Sleep -Seconds 4
try {
    $health = Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/health" -TimeoutSec 5
    Write-Host "[PASS] Backend healthy: $($health.app) v$($health.version) | Mode: $($health.operating_mode)" -ForegroundColor Green
} catch {
    Write-Host "[FAIL] Backend health check failed on port 8000." -ForegroundColor Red
}

try {
    $feResp = Invoke-WebRequest -Uri "http://127.0.0.1:3000" -TimeoutSec 5 -UseBasicParsing
    Write-Host "[PASS] Frontend healthy: HTTP $($feResp.StatusCode)" -ForegroundColor Green
} catch {
    Write-Host "[FAIL] Frontend health check failed on port 3000." -ForegroundColor Red
}

$LanIp = (Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.IPAddress -notlike "127.*" -and $_.IPAddress -notlike "169.254.*" } | Select-Object -First 1).IPAddress
Write-Host ""
Write-Host "TerraNexus AI Local URL : http://localhost:3000" -ForegroundColor Green
if ($LanIp) {
    Write-Host "TerraNexus AI Lab LAN   : http://${LanIp}:3000" -ForegroundColor Green
}
Write-Host "Hardware Setup Wizard   : http://localhost:3000/hardware-setup" -ForegroundColor Cyan
Write-Host "Credentials file        : backend\.terranexus-lab-secrets.env (or your .env)" -ForegroundColor Yellow
