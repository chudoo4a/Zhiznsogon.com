#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

# Dev defaults (override via environment)
export TRAVEL_JWT_SECRET="${TRAVEL_JWT_SECRET:-dev-secret-change-me}"
export TRAVEL_CORS_ORIGINS="${TRAVEL_CORS_ORIGINS:-http://localhost:5173,http://127.0.0.1:5173}"

# Optional: activate venv if present
if [[ -f ".venv/bin/activate" ]]; then
  # shellcheck disable=SC1091
  source .venv/bin/activate
fi

exec uvicorn api.main:app --host 0.0.0.0 --port 8000
