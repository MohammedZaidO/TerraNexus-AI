@echo off
setlocal
title TerraNexus AI 2.0 — Physical Calibration & Experiment Wizard
echo ========================================================================
echo   TerraNexus AI 2.0 — Windows Calibration ^& Reliability Wizard
echo ========================================================================
echo.
echo [1/2] Starting TerraNexus Backend (:8000) and Frontend (:3000)...
call "%~dp0START_TERRANEXUS.bat"
echo [2/2] Opening Calibration ^& Experiment Wizard in your browser...
timeout /t 3 /nobreak >nul
start "" "http://localhost:3000/hardware-setup#wizard"
echo.
echo Tip: Close Arduino IDE Serial Monitor before clicking Connect on COM6.
echo ========================================================================
endlocal
