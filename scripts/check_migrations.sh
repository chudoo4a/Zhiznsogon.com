#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

TMPDIR=$(mktemp -d)
trap 'rm -rf "$TMPDIR"' EXIT

export TRAVEL_DATABASE_URL="sqlite:///${TMPDIR}/check.db"
export TRAVEL_AUTO_INIT_DB=0

alembic upgrade head
echo "OK: alembic upgrade head on clean DB"
