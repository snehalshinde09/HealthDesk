@echo off
setlocal
cd /d "%~dp0"
title HealthDesk setup

echo ============================================================
echo   HealthDesk - one-time setup (needs internet, ~5-10 min)
echo ============================================================
echo.

rem ---- find Python 3.10+ -------------------------------------------------
set "PY="
py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)" >nul 2>&1 && set "PY=py -3"
if not defined PY (
  python -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)" >nul 2>&1 && set "PY=python"
)
if not defined PY (
  echo [X] Python 3.10 or newer was not found.
  echo     Install it from https://www.python.org/downloads/
  echo     and tick "Add python.exe to PATH" in the installer. Then run this file again.
  echo.
  pause
  exit /b 1
)
for /f "delims=" %%v in ('%PY% -c "import sys; print(sys.version.split()[0])"') do echo [OK] Found Python %%v

rem ---- virtual environment ----------------------------------------------
if exist ".venv\Scripts\python.exe" (
  .venv\Scripts\python.exe -c "import sys" >nul 2>&1 || (
    echo [!] Existing .venv is broken ^(probably copied from another computer^). Recreating it.
    rmdir /s /q .venv
  )
)
if not exist ".venv\Scripts\python.exe" (
  echo [..] Creating virtual environment
  %PY% -m venv .venv || goto :fail
)

echo [..] Installing packages - this is the slow part
.venv\Scripts\python.exe -m pip install --upgrade pip --quiet || goto :fail
.venv\Scripts\python.exe -m pip install -r requirements.txt --quiet || goto :fail
echo [OK] Packages installed

if not exist ".env" copy ".env.example" ".env" >nul && echo [OK] Created .env settings file

echo [..] Downloading the AI model and building the search index
.venv\Scripts\python.exe run_app.py --prepare || goto :fail

echo.
echo ============================================================
echo   Setup complete. Double-click start_windows.bat to run.
echo ============================================================
echo.
pause
exit /b 0

:fail
echo.
echo [X] Setup failed. Read the message above, check your internet
echo     connection, and run setup_windows.bat again.
echo.
pause
exit /b 1
