#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../frontend"

if [[ ! -d node_modules ]]; then
  npm install
fi
if [[ ! -f .env && -f .env.example ]]; then
  cp .env.example .env
fi
exec npm run dev
