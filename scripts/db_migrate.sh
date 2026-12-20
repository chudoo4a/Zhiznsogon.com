#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [ -f .env ]; then
  set -a
  # shellcheck disable=SC1091
  source .env
  set +a
fi
export TRAVEL_DATABASE_URL="${TRAVEL_DATABASE_URL:-sqlite:///./travel_website.db}"
alembic upgrade head
