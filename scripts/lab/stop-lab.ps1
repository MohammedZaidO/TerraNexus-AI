<#
.SYNOPSIS
  TerraNexus AI — Stop Laboratory Services
#>
$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$PidDir = Join-Path $RepoRoot ".lab-pids"

Write-Host "=== Stopping TerraNexus AI Lab Services ===" -ForegroundColor Yellow

foreach ($name in @("backend","frontend","camera_relay","mosquitto")) {
    $pf = Join-Path $PidDir "$name.pid"
    if (Test-Path $pf) {
        $procId = Get-Content $pf | Select-Object -First 1
        if ($procId) {
            cmd.exe /c "taskkill /PID $procId /T /F" 2>$null | Out-Null
            Stop-Process -Id $procId -Force -ErrorAction SilentlyContinue
            Write-Host "[OK] Stopped $name (PID $procId)" -ForegroundColor Green
        }
        Remove-Item $pf -Force -ErrorAction SilentlyContinue
    }
}

if (Get-Command docker -ErrorAction SilentlyContinue) {
    Push-Location $RepoRoot
    docker compose --profile full stop mosquitto 2>$null | Out-Null
    Pop-Location
}

Write-Host "All TerraNexus AI laboratory services stopped." -ForegroundColor Green
