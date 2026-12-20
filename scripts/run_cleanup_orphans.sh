#!/usr/bin/env bash
set -euo pipefail
# Safe dry-run by default. Pass --apply --yes to actually move files to trash.
python3 scripts/cleanup_orphan_uploads.py "$@"
