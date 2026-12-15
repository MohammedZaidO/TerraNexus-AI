@echo off
setlocal
title TerraNexus AI - Stop Servers

echo Stopping TerraNexus AI Backend (port 8000) and Frontend (port 3000)...

:: Close named windows started by START_TERRANEXUS.bat
taskkill /FI "WINDOWTITLE eq TerraNexus Backend*" /T /F >nul 2>&1
taskkill /FI "WINDOWTITLE eq TerraNexus Frontend*" /T /F >nul 2>&1

:: Also stop any remaining listeners on ports 8000 and 3000
for /f "tokens=5" %%a in ('netstat -aon ^| findstr ":8000 " ^| findstr "LISTENING"') do (
    taskkill /PID %%a /T /F >nul 2>&1
)
for /f "tokens=5" %%a in ('netstat -aon ^| findstr ":3000 " ^| findstr "LISTENING"') do (
    taskkill /PID %%a /T /F >nul 2>&1
)

echo [OK] TerraNexus AI servers stopped. COM port is now released.
pause
