@echo off
setlocal enabledelayedexpansion
title TerraNexus AI - Windows One-Click Setup

echo ============================================================
echo   TerraNexus AI - Windows 11 Setup (No Docker/MQTT Needed)
echo ============================================================
echo.

cd /d "%~dp0"

:: 1. Check Python 3.10+
set "PYTHON_CMD="
where python >nul 2>&1
if %ERRORLEVEL%==0 (
    set "PYTHON_CMD=python"
) else (
    where py >nul 2>&1
    if %ERRORLEVEL%==0 (
        set "PYTHON_CMD=py -3"
    )
)
if "%PYTHON_CMD%"=="" (
    echo [ERROR] Python 3.10+ not found. Install from https://www.python.org/downloads/
    echo         Make sure to check "Add Python to PATH" during installation.
    pause
    exit /b 1
)
echo [OK] Python detected: %PYTHON_CMD%
%PYTHON_CMD% --version

:: 2. Check Node.js 18+
where node >nul 2>&1
if not %ERRORLEVEL%==0 (
    echo [ERROR] Node.js 18+ not found. Install LTS from https://nodejs.org/
    pause
    exit /b 1
)
echo [OK] Node.js detected:
node -v
call npm -v

:: 3. Create .env if missing (safe local credentials; never committed to Git)
if not exist ".env" (
    echo.
    echo [1/4] Creating local .env configuration...
    (
        echo DATABASE_URL=sqlite:///./terranexus.db
        echo DEFAULT_OPERATING_MODE=simulation
        echo OPERATOR_USERNAME=operator
        echo OPERATOR_PASSWORD=terranexus-lab-op
        echo VIEWER_USERNAME=viewer
        echo VIEWER_PASSWORD=terranexus-lab-vw
        echo CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000
        echo # Optional external LLM (leave blank for 100%% offline bilingual assistant)
        echo LLM_BASE_URL=
        echo LLM_API_KEY=
        echo LLM_MODEL=llama3.1:8b
    ) > ".env"
    copy /Y ".env" "backend\.env" >nul
    echo [OK] Created .env and backend\.env (Operator: operator / terranexus-lab-op)
) else (
    if not exist "backend\.env" copy /Y ".env" "backend\.env" >nul
    echo [OK] Existing .env preserved.
)

:: 4. Backend virtual environment + dependencies (PySerial, ONNX Runtime CPU, SciPy, FastAPI)
echo.
echo [2/4] Setting up Python backend virtual environment (backend\.venv)...
if not exist "backend\.venv\Scripts\python.exe" (
    %PYTHON_CMD% -m venv "backend\.venv"
    if not %ERRORLEVEL%==0 (
        echo [ERROR] Failed to create backend\.venv
        pause
        exit /b 1
    )
)
echo Installing Python packages (FastAPI, PySerial, ONNX Runtime CPU, SciPy, OpenCV)...
"backend\.venv\Scripts\python.exe" -m pip install --upgrade pip
"backend\.venv\Scripts\python.exe" -m pip install -r "backend\requirements.txt"
if not %ERRORLEVEL%==0 (
    echo [ERROR] Failed to install backend Python dependencies.
    pause
    exit /b 1
)

:: 5. Frontend npm install + production build
echo.
echo [3/4] Installing frontend packages (frontend\node_modules)...
pushd frontend
call npm install
if not %ERRORLEVEL%==0 (
    popd
    echo [ERROR] npm install failed.
    pause
    exit /b 1
)
echo.
echo [4/4] Building Next.js production frontend...
call npm run build
if not %ERRORLEVEL%==0 (
    popd
    echo [ERROR] Next.js production build failed.
    pause
    exit /b 1
)
popd

echo.
echo ============================================================
echo   SETUP COMPLETE!
echo   Next step: Double-click START_TERRANEXUS.bat
echo   Dashboard URL : http://localhost:3000
echo   Hardware Setup: http://localhost:3000/hardware-setup
echo   Operator Login: operator / terranexus-lab-op
echo ============================================================
echo.
pause
