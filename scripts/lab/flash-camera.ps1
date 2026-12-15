<#
.SYNOPSIS
  Flash TerraScout ESP32-CAM Firmware via PlatformIO (AI-Thinker OV2640)
.EXAMPLE
  .\scripts\lab\flash-camera.ps1 -Port COM5
#>
param(
    [string]$Port = "",
    [switch]$Monitor
)

$ErrorActionPreference = "Stop"
$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$CamDir = Join-Path $RepoRoot "firmware\terrascout-cam"
$Secrets = Join-Path $CamDir "include\secrets.h"

if (-not (Test-Path $Secrets)) {
    Write-Host "[ERROR] Missing firmware\terrascout-cam\include\secrets.h" -ForegroundColor Red
    Write-Host "Copy include\secrets.h.example to include\secrets.h and enter your lab Wi-Fi credentials first." -ForegroundColor Yellow
    exit 1
}

Write-Host "REMINDER: Before flashing ESP32-CAM, jumper IO0 to GND and press RST." -ForegroundColor Yellow
Read-Host "Press Enter when ESP32-CAM is in flash mode"

Push-Location $CamDir
$argsList = @("run", "-e", "esp32cam", "-t", "upload")
if ($Port -ne "") { $argsList += @("--upload-port", $Port) }

Write-Host "[INFO] Flashing ESP32-CAM..." -ForegroundColor Cyan
pio @argsList
Write-Host "DONE! Remove the IO0 -> GND jumper and press RST to boot." -ForegroundColor Green
if ($Monitor) {
    pio device monitor -b 115200
}
Pop-Location
