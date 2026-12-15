<#
.SYNOPSIS
  Flash TerraScout X1 Primary ESP32 DevKit Firmware via PlatformIO
.EXAMPLE
  .\scripts\lab\flash-robot.ps1 -Profile esp32dev -Port COM4
#>
param(
    [ValidateSet("esp32dev","esp32dev_bme280")]
    [string]$Profile = "esp32dev",
    [string]$Port = "",
    [switch]$Monitor
)

$ErrorActionPreference = "Stop"
$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$FwDir = Join-Path $RepoRoot "firmware\terrascout-x1"
$Secrets = Join-Path $FwDir "include\secrets.h"

if (-not (Test-Path $Secrets)) {
    Write-Host "[ERROR] Missing firmware\terrascout-x1\include\secrets.h" -ForegroundColor Red
    Write-Host "Copy include\secrets.h.example to include\secrets.h and enter your lab Wi-Fi & MQTT IP first." -ForegroundColor Yellow
    exit 1
}

Push-Location $FwDir
$argsList = @("run", "-e", $Profile, "-t", "upload")
if ($Port -ne "") { $argsList += @("--upload-port", $Port) }
if ($Monitor) { $argsList += @("-t", "monitor") }

Write-Host "[INFO] Flashing TerraScout X1 ($Profile)..." -ForegroundColor Cyan
pio @argsList
Pop-Location
