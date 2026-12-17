#!/usr/bin/env bash
# Restores the TechParity database from a backup.sh copy (.db.gz) or a pre-migration copy (.db).
#
#   sudo deploy/restore.sh --list                         # backups on the host and pre-migration copies in the volume
#   sudo deploy/restore.sh --dry-run <backup.db.gz>       # checks the backup and explains; changes nothing
#   sudo deploy/restore.sh <backup.db.gz | backup.db>     # restores it
#   sudo deploy/restore.sh volume:pre-migrate-<stamp>.db  # restores a pre-migration copy from /data/backups
#
# What a restore does:
#   1. checks the backup with PRAGMA integrity_check (refuses a damaged file);
#   2. stops the api container (the web container keeps answering, with 502 for /api, for the few seconds this takes);
#   3. keeps the current database in the volume as /data/techparity.db.pre-restore-<time>, then copies the backup over
#      it and checks the result (backend/scripts/dbbackup.py restore);
#   4. starts the api container again. Its entrypoint runs `alembic upgrade head`, so a backup taken before a newer
#      release is brought up to date; to go back to an older release instead, see "Rollback" in deploy/DEPLOY.md.
# Everything written since the backup was taken is lost (it stays in the pre-restore copy).
set -euo pipefail

DEPLOY_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
compose() { docker compose --project-directory "$DEPLOY_DIR" -f "$DEPLOY_DIR/docker-compose.yml" "$@"; }
BACKUP_DIR="${BACKUP_DIR:-$(sed -n 's/^BACKUP_DIR=//p' "$DEPLOY_DIR/.env" 2>/dev/null | tail -n 1)}"
BACKUP_DIR="${BACKUP_DIR:-/var/backups/techparity}"

usage() { sed -n '2,6p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//' >&2; exit 2; }

if [ "${1:-}" = "--list" ]; then
  echo "On the host ($BACKUP_DIR), newest first:"
  ls -1t "$BACKUP_DIR"/techparity-*.db.gz 2>/dev/null || echo "  none"
  echo "Pre-migration copies in the volume (restore with volume:<name>):"
  compose exec -T api sh -c 'ls -1t /data/backups/ 2>/dev/null | grep "^pre-migrate-" || echo "  none"'
  exit 0
fi

DRY_RUN=0
if [ "${1:-}" = "--dry-run" ]; then DRY_RUN=1; shift; fi
[ $# -eq 1 ] || usage
SOURCE=$1

WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
chmod 700 "$WORK"

# The backup goes to the container as a single read-only file mount. A file is readable by the container's app user
# through a bind mount even though its folder ($WORK, root only) is not.
case "$SOURCE" in
  volume:*)
    name="${SOURCE#volume:}"
    case "$name" in */* | '') echo "Give just the file name from --list, e.g. volume:pre-migrate-20261202-031500.db" >&2; exit 2 ;; esac
    compose cp "api:/data/backups/$name" "$WORK/restore.db"
    ;;
  *.gz)
    [ -f "$SOURCE" ] || { echo "No such file: $SOURCE" >&2; exit 1; }
    gzip -dc "$SOURCE" > "$WORK/restore.db"
    ;;
  *)
    [ -f "$SOURCE" ] || { echo "No such file: $SOURCE" >&2; exit 1; }
    cp "$SOURCE" "$WORK/restore.db"
    ;;
esac
chmod 644 "$WORK/restore.db"

in_api() { # a one-off api container with the database volume and the backup mounted, without the server
  compose run --rm --no-deps -T --entrypoint python -v "$WORK/restore.db:/restore/backup.db:ro" api "$@"
}

echo "Checking $SOURCE ..."
in_api scripts/dbbackup.py check /restore/backup.db

if [ "$DRY_RUN" = 1 ]; then
  cat <<EOF

Dry run: nothing was changed. The backup is readable and passes integrity_check.
Without --dry-run this would:
  1. stop the api container (docker compose stop api);
  2. keep the current /data/techparity.db as /data/techparity.db.pre-restore-<time> in the db-data volume;
  3. copy this backup over /data/techparity.db and check it again;
  4. start the api container (docker compose up -d api), which runs any pending migrations, and wait until healthy.
Everything written after this backup was taken would be gone from the live database (kept only in the pre-restore copy).
EOF
  exit 0
fi

echo "Stopping the API ..."
compose stop api
if ! in_api scripts/dbbackup.py restore /restore/backup.db; then
  echo "Restore failed; starting the API on the database it had before" >&2
  compose up -d api
  exit 1
fi

echo "Starting the API (it runs pending migrations first) ..."
compose up -d api
for _ in $(seq 1 60); do
  status="$(docker inspect --format '{{.State.Health.Status}}' "$(compose ps -q api)" 2>/dev/null || true)"
  if [ "$status" = healthy ]; then
    echo "Restored from $SOURCE; the API is healthy."
    exit 0
  fi
  sleep 3
done
echo "The API did not report healthy within 3 minutes; check: docker compose logs api" >&2
exit 1
