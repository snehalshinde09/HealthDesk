#!/usr/bin/env bash
# Start HealthDesk on macOS / Linux.  Run with:  bash start_mac.sh
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then
  echo "Setup has not been run yet. Run:  bash setup_mac.sh"
  exit 1
fi
exec .venv/bin/python run_app.py
