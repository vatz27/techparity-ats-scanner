#!/usr/bin/env bash
# Google sign-in end-to-end run, fully isolated from the dev servers (8000 / 5173), backend/.env's values and
# backend/techparity.db:
#   fake IdP      http://127.0.0.1:9100   (e2e/fake_idp.py)
#   e2e backend   http://127.0.0.1:8001   (ENV=dev, throwaway sqlite in a temp dir)
#   e2e frontend  http://localhost:5174   (Vite, /api proxied to 8001)
# then e2e/check_fake_idp.py and e2e/sso.e2e.mjs. Everything started here is stopped on exit.
#
#   e2e/run_e2e.sh                 # all scenarios
#   E2E_ONLY=a,h e2e/run_e2e.sh    # some scenarios
#   E2E_OUT=/some/dir              # screenshots + logs (default: $TMPDIR/techparity-sso-e2e)
#   E2E_HEADED=1 / E2E_KEEP_TMP=1  # watch the browser / keep the temp database
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PY="$ROOT/backend/.venv/bin/python"
NODE="${NODE:-/opt/homebrew/bin/node}"
OUT="${E2E_OUT:-${TMPDIR:-/tmp}/techparity-sso-e2e}"
IDP_PORT=9100 API_PORT=8001 WEB_PORT=5174
mkdir -p "$OUT/logs"

for port in $IDP_PORT $API_PORT $WEB_PORT; do
  if lsof -nP -iTCP:"$port" -sTCP:LISTEN >/dev/null 2>&1; then
    echo "port $port is already in use; stop whatever holds it (lsof -nP -iTCP:$port) and re-run" >&2
    exit 1
  fi
done

TMP="$(mktemp -d "${TMPDIR:-/tmp}/techparity-e2e.XXXXXX")"
PIDS=()
cleanup() {
  local status=$?
  for pid in "${PIDS[@]:-}"; do
    [ -n "$pid" ] || continue
    pkill -TERM -P "$pid" 2>/dev/null || true
    kill -TERM "$pid" 2>/dev/null || true
  done
  wait 2>/dev/null || true
  if [ "${E2E_KEEP_TMP:-0}" = 1 ]; then echo "kept $TMP"; else rm -rf "$TMP"; fi
  exit "$status"
}
trap cleanup EXIT INT TERM

wait_for() {  # url, name (its log is $OUT/logs/<name>.log), pid
  for _ in $(seq 1 120); do
    if curl -sf -o /dev/null "$1"; then return 0; fi
    if ! kill -0 "$3" 2>/dev/null; then
      echo "$2 exited; last lines of $OUT/logs/$2.log:" >&2
      tail -30 "$OUT/logs/$2.log" >&2
      exit 1
    fi
    sleep 0.5
  done
  echo "$2 did not come up at $1; see $OUT/logs/$2.log" >&2
  exit 1
}

# Every setting the app reads is given explicitly: config.py loads backend/.env with override=False, so a variable
# already in the environment (even an empty one) wins over the file.
export ENV=dev
export DATABASE_URL="sqlite:///$TMP/e2e.db"
SECRET_KEY="$("$PY" -c 'import secrets, string; a = string.ascii_letters + string.digits; print("".join(secrets.choice(a) for _ in range(48)))')"
export SECRET_KEY
export SEED_DEMO_DATA=false
export GOOGLE_CLIENT_ID=e2e-client
export GOOGLE_CLIENT_SECRET=e2e-secret
export GOOGLE_DISCOVERY_URL="http://127.0.0.1:$IDP_PORT/.well-known/openid-configuration"
export PUBLIC_BASE_URL="http://localhost:$WEB_PORT"
export ADMIN_EMAILS=admin@example.com
export CORS_ORIGINS="http://localhost:$WEB_PORT"
export DEV_LOGIN="${E2E_DEV_LOGIN:-false}"
export SCAN_ENGINE=rules
export ANTHROPIC_API_KEY=
export BCRYPT_ROUNDS=4
export LOGIN_ATTEMPTS_PER_MINUTE=1000
export REGISTRATIONS_PER_HOUR=1000
export SSO_ATTEMPTS_PER_MINUTE=1000  # every scenario signs in, all from 127.0.0.1

echo "== settings the e2e backend will run with"
(cd "$ROOT/backend" && "$PY" -c '
from app.config import settings as s
for name in ("env", "database_url", "seed_demo_data", "admin_emails", "cors_origins", "google_client_id",
             "google_discovery_url", "public_base_url", "dev_login",
             "scan_engine", "anthropic_key_set", "sso_attempts_per_minute"):
    print(f"   {name} = {getattr(s, name, "<not defined>")}")
assert s.database_url.startswith("sqlite:///'"$TMP"'"), "e2e backend would not use the temp database"
')

"$PY" "$ROOT/e2e/fake_idp.py" --port "$IDP_PORT" >"$OUT/logs/idp.log" 2>&1 &
IDP_PID=$!
PIDS+=("$IDP_PID")
wait_for "http://127.0.0.1:$IDP_PORT/health" idp "$IDP_PID"

(cd "$ROOT/backend" && .venv/bin/alembic upgrade head) >"$OUT/logs/migrate.log" 2>&1 \
  || { cat "$OUT/logs/migrate.log"; exit 1; }
(cd "$ROOT/backend" && exec .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port "$API_PORT") >"$OUT/logs/backend.log" 2>&1 &
API_PID=$!
PIDS+=("$API_PID")
wait_for "http://127.0.0.1:$API_PORT/api/health" backend "$API_PID"

(cd "$ROOT/frontend" && API_URL="http://127.0.0.1:$API_PORT" PATH="/opt/homebrew/bin:$PATH" \
  exec "$NODE" node_modules/.bin/vite --port "$WEB_PORT" --strictPort) >"$OUT/logs/frontend.log" 2>&1 &
WEB_PID=$!
PIDS+=("$WEB_PID")
wait_for "http://localhost:$WEB_PORT/" frontend "$WEB_PID"
wait_for "http://localhost:$WEB_PORT/api/health" frontend "$WEB_PID"  # the /api proxy reaches the e2e backend

echo "== fake IdP self-check"
"$PY" "$ROOT/e2e/check_fake_idp.py" --idp "http://127.0.0.1:$IDP_PORT" >"$OUT/logs/idp-check.log" 2>&1 \
  || { cat "$OUT/logs/idp-check.log"; exit 1; }
tail -1 "$OUT/logs/idp-check.log"

echo "== browser scenarios (screenshots in $OUT)"
E2E_WEB="http://localhost:$WEB_PORT" E2E_API="http://127.0.0.1:$API_PORT" E2E_IDP="http://127.0.0.1:$IDP_PORT" \
  E2E_DB="$TMP/e2e.db" E2E_OUT="$OUT" "$NODE" "$ROOT/e2e/sso.e2e.mjs"
