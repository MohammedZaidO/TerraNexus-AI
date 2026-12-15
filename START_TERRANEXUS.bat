@echo off
setlocal
title TerraNexus AI - Launcher

cd /d "%~dp0"

echo ============================================================
echo   Starting TerraNexus AI (Backend :8000 + Frontend :3000)
echo ============================================================
echo.

if not exist "backend\.venv\Scripts\uvicorn.exe" (
    echo [ERROR] backend\.venv not found. Please run SETUP_WINDOWS.bat first!
    pause
    exit /b 1
)

if not exist "frontend\.next" (
    echo [ERROR] frontend\.next build not found. Please run SETUP_WINDOWS.bat first!
    pause
    exit /b 1
)

if not exist "backend\.env" (
    if exist ".env" copy /Y ".env" "backend\.env" >nul
)

echo [1/2] Launching FastAPI Backend + PySerial Gateway + CPU ONNX ML on http://127.0.0.1:8000 ...
start "TerraNexus Backend (Port 8000)" cmd /k "cd /d ""%~dp0backend"" && ""%~dp0backend\.venv\Scripts\uvicorn.exe"" app.main:app --host 127.0.0.1 --port 8000"

echo [2/2] Launching Next.js Dashboard on http://localhost:3000 ...
start "TerraNexus Frontend (Port 3000)" cmd /k "cd /d ""%~dp0frontend"" && npm run start -- -H 127.0.0.1 -p 3000"

echo.
echo Waiting 5 seconds for servers to initialize...
timeout /t 5 /nobreak >nul

echo Checking backend health...
powershell -NoProfile -Command "try { $r = Invoke-WebRequest -UseBasicParsing http://127.0.0.1:8000/api/health -TimeoutSec 5; Write-Host '[OK] Backend healthy:' $r.StatusCode } catch { Write-Host '[WAIT] Backend still starting... refresh browser in 5 seconds.' }"

echo.
echo ============================================================
echo   TerraNexus AI is READY!
echo.
echo   Dashboard URL : http://localhost:3000
echo   Hardware Setup: http://localhost:3000/hardware-setup
echo   Live AI Vision: http://localhost:3000/plant-health
echo   Research Eval : http://localhost:3000/research
echo.
echo   Operator Login: operator / terranexus-lab-op
echo   Viewer Login  : viewer   / terranexus-lab-vw
echo.
echo   REMINDER: Close Arduino IDE Serial Monitor before clicking
echo   Connect on the Hardware Setup page!
echo   To stop both servers cleanly, run STOP_TERRANEXUS.bat
echo ============================================================
echo.

start "" "http://localhost:3000"
pause
