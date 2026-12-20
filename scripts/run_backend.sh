#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

# Required/optional env (no insecure default secret)
if [[ -z "${TRAVEL_JWT_SECRET:-}" ]]; then
  echo "ERROR: TRAVEL_JWT_SECRET is not set. Export a strong secret before starting backend." >&2
  exit 1
fi
export TRAVEL_CORS_ORIGINS="${TRAVEL_CORS_ORIGINS:-http://localhost:5173,http://127.0.0.1:5173}"

# Optional: activate venv if present
if [[ -f ".venv/bin/activate" ]]; then
  # shellcheck disable=SC1091
  source .venv/bin/activate
fi

exec uvicorn api.main:app --host 0.0.0.0 --port 8000
