#!/usr/bin/env bash
# HealthDesk one-time setup for macOS / Linux.  Run with:  bash setup_mac.sh
set -e
cd "$(dirname "$0")"

echo "============================================================"
echo "  HealthDesk - one-time setup (needs internet, ~5-10 min)"
echo "============================================================"

PY=""
for c in python3 python; do
  if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)'; then
    PY="$c"; break
  fi
done
if [ -z "$PY" ]; then
  echo "[X] Python 3.10 or newer was not found. Install it from https://www.python.org/downloads/ and run this again."
  exit 1
fi
echo "[OK] Found $($PY --version)"

if [ -x .venv/bin/python ] && ! .venv/bin/python -c 'import sys' >/dev/null 2>&1; then
  echo "[!] Existing .venv is broken (probably copied from another computer). Recreating it."
  rm -rf .venv
fi
[ -x .venv/bin/python ] || { echo "[..] Creating virtual environment"; "$PY" -m venv .venv; }

echo "[..] Installing packages - this is the slow part"
.venv/bin/python -m pip install --upgrade pip --quiet
.venv/bin/python -m pip install -r requirements.txt --quiet
echo "[OK] Packages installed"

[ -f .env ] || { cp .env.example .env; echo "[OK] Created .env settings file"; }

echo "[..] Downloading the AI model and building the search index"
.venv/bin/python run_app.py --prepare

echo
echo "Setup complete. Start the app with:  bash start_mac.sh"
