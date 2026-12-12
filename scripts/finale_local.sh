#!/bin/sh
# The finale table demo on this laptop: no sleeping server, nobody else's clicks, and the mic works (localhost).
# Usage: sh scripts/finale_local.sh   then open http://localhost:8090   (Ctrl+C to stop)
# The Sarvam key is read from .env if it is there; without it Vaido still runs on its fallbacks.
cd "$(dirname "$0")/.." || exit 1
if [ -f .env ]; then set -a; . ./.env; set +a; fi
export DB_PATH="${DB_PATH:-data_store/finale.db}" DEMO_AUTOSEED=1 PUBLIC_DEMO=1
mkdir -p data_store
echo "Vaido on http://localhost:${PORT:-8090}  (data: $DB_PATH; delete that file for a fresh demo pharmacy)"
exec .venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port "${PORT:-8090}"
