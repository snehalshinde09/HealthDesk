@echo off
cd /d "%~dp0"
title HealthDesk
if not exist ".venv\Scripts\python.exe" (
  echo Setup has not been run yet. Double-click setup_windows.bat first.
  echo.
  pause
  exit /b 1
)
.venv\Scripts\python.exe run_app.py
echo.
echo HealthDesk has stopped.
pause
