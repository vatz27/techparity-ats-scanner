#!/usr/bin/env bash
# Start the API (http://127.0.0.1:8000) and the web app (http://localhost:5173) together. Ctrl+C stops both.
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -d backend/.venv ]; then
  python3 -m venv backend/.venv
  backend/.venv/bin/pip install -q -r backend/requirements-dev.txt
fi
if [ ! -d frontend/node_modules ]; then
  (cd frontend && npm install --no-audit --no-fund)
fi

# Any ENV other than dev, development, local or test (unset included) runs the production startup checks.
export ENV="${ENV:-dev}"
export SECRET_KEY="${SECRET_KEY:-dev-only-secret-change-me-in-production-0123456789}"
# Local dev only: seed the demo accounts and turn on the dev sign-in (Login page and the one-click Demo Admin), so
# the app works before Google is set up. The API refuses both outside a dev ENV.
export SEED_DEMO_DATA="${SEED_DEMO_DATA:-true}"
export DEV_LOGIN="${DEV_LOGIN:-true}"

# The API refuses to start on an out-of-date schema, so bring the database to the newest migration first.
(cd backend && .venv/bin/alembic upgrade head)
(cd backend && .venv/bin/uvicorn app.main:app --reload --port 8000) &
API_PID=$!
trap 'kill $API_PID 2>/dev/null' EXIT

cd frontend && npm run dev
