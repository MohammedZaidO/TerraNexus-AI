<#
.SYNOPSIS
  TerraNexus AI — Windows Laboratory System & Readiness Check
#>
$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..\..")
Write-Host "=== TerraNexus AI Lab System Check ===" -ForegroundColor Cyan

function Check-Cmd($label, $cmd) {
    if (Get-Command $cmd -ErrorAction SilentlyContinue) {
        Write-Host "[OK]   $label ($cmd found)" -ForegroundColor Green
    } else {
        Write-Host "[MISS] $label ($cmd not found in PATH)" -ForegroundColor Yellow
    }
}

Check-Cmd "Python 3" "python"
Check-Cmd "Node.js" "node"
Check-Cmd "npm" "npm"
Check-Cmd "PlatformIO CLI" "pio"
Check-Cmd "Docker (optional)" "docker"
Check-Cmd "Mosquitto (optional)" "mosquitto"

Write-Host "`n--- Serial COM Ports (ESP32 / FTDI) ---" -ForegroundColor Cyan
$ports = [System.IO.Ports.SerialPort]::GetPortNames()
if ($ports.Count -gt 0) {
    $ports | ForEach-Object { Write-Host "  Found $_" -ForegroundColor Green }
} else {
    Write-Host "  No COM ports detected (plug in ESP32 USB or FTDI adapter)." -ForegroundColor Yellow
}

Write-Host "`n--- Credential Files ---" -ForegroundColor Cyan
foreach ($f in @(".env", "firmware\terrascout-x1\include\secrets.h", "firmware\terrascout-cam\include\secrets.h")) {
    $full = Join-Path $RepoRoot $f
    if (Test-Path $full) {
        Write-Host "[OK]   $f present" -ForegroundColor Green
    } else {
        Write-Host "[TODO] $f not created yet (copy from .example)" -ForegroundColor Yellow
    }
}

Write-Host "`n--- Live Service Health ---" -ForegroundColor Cyan
try {
    $h = Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/health" -TimeoutSec 3
    Write-Host "[OK]   Backend API: $($h.status) | Protocol v$($h.protocol_version) | Mode: $($h.operating_mode)" -ForegroundColor Green
} catch {
    Write-Host "[DOWN] Backend API not reachable at http://127.0.0.1:8000/api/health" -ForegroundColor Yellow
}

try {
    $fe = Invoke-WebRequest -Uri "http://127.0.0.1:3000" -TimeoutSec 3 -UseBasicParsing
    Write-Host "[OK]   Frontend PWA: HTTP $($fe.StatusCode)" -ForegroundColor Green
} catch {
    Write-Host "[DOWN] Frontend PWA not reachable at http://127.0.0.1:3000" -ForegroundColor Yellow
}
