#!/usr/bin/env bash
# Runs once, when the dev container is first created.
# Re-run manually any time with:  bash .devcontainer/post-create.sh

set -euo pipefail
cd /workspace

echo "==> Python dependencies"
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

echo "==> Environment file"
if [ ! -f .env ]; then
  cp .env.example .env
  echo "    created .env from .env.example"
else
  echo "    .env already exists, left alone"
fi

# No Node step: the interface is a single HTML file served by FastAPI.

echo "==> Verification"
# Does not fail the build. The corpus checks are expected to fail until the
# seed documents are replaced with real sourced ones.
python verify_setup.py || true

cat <<'EOF'

Container ready.

  Run the stack:   F5 -> "Full stack: API + web"
  Just the API:    F5 -> "API: uvicorn (reload)"
  Any command:     Ctrl+Shift+P -> "Tasks: Run Task"

The database is already running as the `db` service. Seed it with the
"db: seed corpus" task once you are ready.
EOF
