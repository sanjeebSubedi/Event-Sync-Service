#!/usr/bin/env bash
#
# Event Sync Service — single-command startup.
#
# Builds the React frontend (if needed) and serves the full app
# (REST API + frontend) from FastAPI on http://localhost:8000.
#
set -euo pipefail

cd "$(dirname "$0")"

echo "==> Installing Python dependencies (uv sync)"
uv sync --quiet

if [ -d "frontend" ]; then
  echo "==> Building React frontend"
  (cd frontend && npm install --silent && npm run build)
fi

echo ""
echo "==> Starting Event Sync Service on http://localhost:8000"
echo "    API docs: http://localhost:8000/docs"
echo ""
exec uv run uvicorn backend.main:app --host 0.0.0.0 --port "${PORT:-8000}"
