@echo off
setlocal
title TerraNexus AI - Apply Incremental Update (No Reinstall Needed)

cd /d "%~dp0"

echo ============================================================
echo   TerraNexus AI - Fast Incremental Update
echo   (No Python/Node reinstall, no Arduino Uno reflash needed)
echo ============================================================
echo.

echo [1/3] Stopping running TerraNexus servers...
taskkill /FI "WINDOWTITLE eq TerraNexus Backend*" /T /F >nul 2>&1
taskkill /FI "WINDOWTITLE eq TerraNexus Frontend*" /T /F >nul 2>&1
for /f "tokens=5" %%a in ('netstat -aon ^| findstr ":8000 " ^| findstr "LISTENING"') do taskkill /PID %%a /T /F >nul 2>&1
for /f "tokens=5" %%a in ('netstat -aon ^| findstr ":3000 " ^| findstr "LISTENING"') do taskkill /PID %%a /T /F >nul 2>&1

echo [2/3] Rebuilding Next.js frontend (~5 seconds)...
pushd frontend
call npm run build
if not %ERRORLEVEL%==0 (
    popd
    echo [ERROR] Frontend build failed.
    pause
    exit /b 1
)
popd

echo [3/3] Restarting TerraNexus AI...
call START_TERRANEXUS.bat
