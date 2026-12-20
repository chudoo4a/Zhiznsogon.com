#!/usr/bin/env bash
set -euo pipefail
# Fail if db.commit()/session.commit() appears outside the session layer.
hits=$(rg -n "\\b(commit_db|db\\.commit\\(|session\\.commit\\()\\b" core api \
  --glob '!core/db/session.py' \
  --glob '!**/__pycache__/**' || true)
if [ -n "$hits" ]; then
  echo "Direct DB commit usage found outside core/db/session.py:"
  echo "$hits"
  exit 1
fi
echo "OK: no direct DB commits outside session layer"
