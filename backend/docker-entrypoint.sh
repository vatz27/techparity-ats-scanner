#!/bin/sh
# Container entrypoint: bring the database to the newest migration, then start the server (the image's CMD).
# The API refuses to start on a schema that is behind, so migrating has to happen first. When a migration is pending
# on an existing database, a copy is saved to /data/backups/pre-migrate-*.db before it runs (see deploy/restore.sh).
# Any failure stops the container here rather than starting the server on a half-migrated database.
set -eu

python scripts/dbbackup.py pre-migrate
alembic upgrade head
exec "$@"
