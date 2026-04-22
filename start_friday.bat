@echo off
title J.A.R.V.I.S / F.R.I.D.A.Y v4.0 — Elite AI Desktop Assistant
color 0B

echo.
echo  ================================================================
echo      J.A.R.V.I.S / F.R.I.D.A.Y v4.0
echo      Elite AI Desktop Assistant — Dual-Mode System
echo  ================================================================
echo.

:: Navigate to script directory
cd /d "%~dp0"

:: Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo  [ERROR] Python not found. Install from https://python.org
    pause
    exit /b 1
)

:: Install dependencies if needed
python -c "import flask" >nul 2>&1
if errorlevel 1 (
    echo  [INFO] Installing dependencies...
    pip install -r requirements.txt
    echo.
)

:: Start Flask server minimized
echo  [BOOT] Starting server at http://localhost:5000 ...
start /min "JARVIS-FRIDAY Server" python app.py

:: Wait and open browser
timeout /t 3 /nobreak >nul
start http://localhost:5000

echo.
echo  ================================================================
echo      ALL SYSTEMS ONLINE
echo      Open: http://localhost:5000
echo      Close this window to stop.
echo  ================================================================
echo.
pause
