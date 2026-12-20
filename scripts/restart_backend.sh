#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

LOG_FILE="${TRAVEL_BACKEND_LOG:-/tmp/backend_v2.log}"

# Load .env if present
if [[ -f ".env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source .env
  set +a
fi

# Dev convenience: persist a local random secret (not committed) if none provided.
if [[ -z "${TRAVEL_JWT_SECRET:-}" ]]; then
  SECRET_FILE=".local_dev_secret"
  if [[ ! -f "$SECRET_FILE" ]]; then
    python3 -c 'import secrets; print(secrets.token_urlsafe(48))' > "$SECRET_FILE"
    chmod 600 "$SECRET_FILE" 2>/dev/null || true
    echo "Generated local dev TRAVEL_JWT_SECRET in $SECRET_FILE"
  fi
  export TRAVEL_JWT_SECRET="$(cat "$SECRET_FILE")"
fi

echo "Stopping existing uvicorn (api.main:app) if running..."
# Try graceful stop first
pkill -f "uvicorn .*api\.main:app" 2>/dev/null || true
sleep 1
# Force if still there
if pgrep -f "uvicorn .*api\.main:app" >/dev/null 2>&1; then
  echo "Force killing remaining uvicorn processes..."
  pkill -9 -f "uvicorn .*api\.main:app" 2>/dev/null || true
  sleep 1
fi

echo "Starting backend (logs: $LOG_FILE)..."
nohup bash scripts/run_backend.sh >"$LOG_FILE" 2>&1 &
sleep 2

if ss -tlnp 2>/dev/null | grep -q ":8000 "; then
  echo "Backend is listening on http://0.0.0.0:8000 (port 8000)."
  echo "Log: $LOG_FILE"
else
  echo "Warning: port 8000 does not appear to be listening. Check log: $LOG_FILE"
  tail -n 40 "$LOG_FILE" 2>/dev/null || true
  exit 1
fi
