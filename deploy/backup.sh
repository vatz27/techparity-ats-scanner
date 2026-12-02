#!/usr/bin/env bash
# Online backup of the TechParity SQLite database. Safe while the app is running.
#
#   sudo deploy/backup.sh          # by hand; the techparity-backup systemd timer runs it nightly (setup-server.sh)
#
# 1. In the api container, SQLite's backup API copies /data/techparity.db (what is still in the WAL included) and the
#    copy must pass PRAGMA integrity_check (backend/scripts/dbbackup.py).
# 2. The copy is moved to BACKUP_DIR on the host, gzipped and readable by root only: it holds people's resumes.
# 3. Copies older than BACKUP_KEEP_DAYS days are deleted.
# 4. If BACKUP_RCLONE_REMOTE is set, the new copy also goes there with rclone (off-server, optional), and copies older
#    than BACKUP_KEEP_DAYS are deleted there too.
#
# Settings (environment first, then deploy/.env, then the default):
#   BACKUP_DIR=/var/backups/techparity   BACKUP_KEEP_DAYS=14   BACKUP_RCLONE_REMOTE=   (e.g. gdrive:techparity-backups)
set -euo pipefail

DEPLOY_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

setting() { # NAME DEFAULT
  local name=$1 default=$2 value
  value="${!name:-}"
  if [ -z "$value" ] && [ -f "$DEPLOY_DIR/.env" ]; then
    value="$(sed -n "s/^${name}=//p" "$DEPLOY_DIR/.env" | tail -n 1)"
    value="${value%\"}" && value="${value#\"}"
  fi
  printf '%s' "${value:-$default}"
}

compose() { docker compose --project-directory "$DEPLOY_DIR" -f "$DEPLOY_DIR/docker-compose.yml" "$@"; }

BACKUP_DIR="$(setting BACKUP_DIR /var/backups/techparity)"
KEEP_DAYS="$(setting BACKUP_KEEP_DAYS 14)"
RCLONE_REMOTE="$(setting BACKUP_RCLONE_REMOTE "")"
case "$KEEP_DAYS" in
  '' | *[!0-9]* | 0) echo "BACKUP_KEEP_DAYS must be a whole number of days, 1 or more (got '$KEEP_DAYS')" >&2; exit 2 ;;
esac

name="techparity-$(date -u +%Y%m%d-%H%M%S).db"
inside="/data/backups/$name"
umask 077
mkdir -p "$BACKUP_DIR"
chmod 700 "$BACKUP_DIR"

cleanup() {
  compose exec -T api rm -f "$inside" >/dev/null 2>&1 || true
  rm -f "${BACKUP_DIR:?}/$name"
}
trap cleanup EXIT

compose exec -T api python scripts/dbbackup.py backup "$inside"
compose cp "api:$inside" "$BACKUP_DIR/$name"
gzip -9 "$BACKUP_DIR/$name"
chmod 600 "$BACKUP_DIR/$name.gz"
gzip -t "$BACKUP_DIR/$name.gz"
echo "Saved $BACKUP_DIR/$name.gz ($(du -h "$BACKUP_DIR/$name.gz" | cut -f1))"

# -mtime +N matches files at least N+1 whole days old, so this keeps the last KEEP_DAYS days.
find "$BACKUP_DIR" -maxdepth 1 -type f -name 'techparity-*.db.gz' -mtime "+$((KEEP_DAYS - 1))" -print -delete \
  | sed 's/^/Deleted old backup /'

if [ -n "$RCLONE_REMOTE" ]; then
  if ! command -v rclone >/dev/null 2>&1; then
    echo "BACKUP_RCLONE_REMOTE is set but rclone is not installed (sudo apt-get install rclone); off-server copy skipped" >&2
    exit 1
  fi
  rclone copy "$BACKUP_DIR/$name.gz" "$RCLONE_REMOTE"
  rclone delete --min-age "${KEEP_DAYS}d" --include 'techparity-*.db.gz' "$RCLONE_REMOTE"
  echo "Copied to $RCLONE_REMOTE"
fi
