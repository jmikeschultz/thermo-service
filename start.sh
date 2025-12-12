#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="/home/david/Code/thermo-service"
VENV_DIR="$PROJECT_DIR/venv"

cd "$PROJECT_DIR"

# activate venv
source "$VENV_DIR/bin/activate"

# run uvicorn in production-ish mode
exec uvicorn app:app \
  --host 0.0.0.0 \
  --port 8080
