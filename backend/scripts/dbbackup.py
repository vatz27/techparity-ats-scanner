"""SQLite backup, check and restore for the Docker deployment (deploy/backup.sh, deploy/restore.sh and the container
entrypoint). Standard library only, apart from `pre-migrate`, which asks the app whether a migration is pending.

    python scripts/dbbackup.py backup DEST       online copy of the live database to DEST, then checked
    python scripts/dbbackup.py check FILE        PRAGMA integrity_check; exit 1 unless it says "ok"
    python scripts/dbbackup.py restore SOURCE    replaces the live database with SOURCE (stop the API first)
    python scripts/dbbackup.py pre-migrate       a backup in BACKUP_DIR when a migration is about to run

The live database is the file in DATABASE_URL (sqlite:///... only). `backup` uses SQLite's online backup API, so it is
safe while the API is writing and includes what is still in the WAL file; a plain `cp` of a WAL database is not.
"""

import os
import sqlite3
import sys
from datetime import UTC, datetime
from pathlib import Path

SQLITE_PREFIX = "sqlite:///"
DEFAULT_DATABASE_URL = "sqlite:///./techparity.db"
# Pre-migration copies kept in BACKUP_DIR; nightly backups are kept by deploy/backup.sh on the host.
KEEP_PRE_MIGRATE = 5
PRE_MIGRATE_PREFIX = "pre-migrate-"
PAGES_PER_STEP = 1024


def live_path() -> Path:
    url = os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL)
    if not url.startswith(SQLITE_PREFIX):
        raise SystemExit(f"DATABASE_URL is not a SQLite file ({url.split(':', 1)[0]}); use the database's own tools")
    return Path(url[len(SQLITE_PREFIX) :].split("?", 1)[0])


def _read_only_uri(path: Path, at_rest: bool) -> str:
    """A read-only connection URI. `at_rest` (no process has the file open, no -wal file beside it) adds immutable=1:
    SQLite then needs no -shm file, so a backup can be read from a read-only folder or mount."""
    return f"file:{path}?mode=ro" + ("&immutable=1" if at_rest else "")


def integrity(path: Path) -> str:
    """'ok', or SQLite's list of problems. Opened read-only, so a check never creates or changes a file."""
    if not path.is_file() or path.stat().st_size == 0:
        return f"{path} is missing or empty"
    at_rest = not path.with_name(f"{path.name}-wal").exists()
    try:
        conn = sqlite3.connect(_read_only_uri(path, at_rest), uri=True)
        try:
            rows = conn.execute("PRAGMA integrity_check").fetchall()
        finally:
            conn.close()
    except sqlite3.DatabaseError as error:
        return f"{path} is not a readable SQLite database ({error})"
    return "; ".join(str(row[0]) for row in rows)


def copy_database(source: Path, dest: Path, *, source_at_rest: bool = False) -> None:
    """Page-by-page copy through SQLite's backup API (readers and writers on `source` keep going meanwhile). The copy
    is switched out of WAL mode, so it is one self-contained file (the API turns WAL back on when it opens it)."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    src = sqlite3.connect(_read_only_uri(source, source_at_rest), uri=True)
    try:
        out = sqlite3.connect(dest)
        try:
            src.backup(out, pages=PAGES_PER_STEP)
            out.execute("PRAGMA journal_mode=DELETE")
        finally:
            out.close()
    finally:
        src.close()


def backup(dest: Path) -> int:
    source = live_path()
    if not source.is_file():
        print(f"No database at {source} yet; nothing to back up", file=sys.stderr)
        return 1
    if dest.exists():
        print(f"{dest} already exists; refusing to overwrite it", file=sys.stderr)
        return 1
    copy_database(source, dest)
    result = integrity(dest)
    if result != "ok":
        dest.unlink(missing_ok=True)
        print(f"Backup failed its integrity check: {result}", file=sys.stderr)
        return 1
    print(f"Backed up {source} to {dest} ({dest.stat().st_size} bytes, integrity ok)")
    return 0


def check(path: Path) -> int:
    result = integrity(path)
    print(f"{path}: {result}")
    return 0 if result == "ok" else 1


def restore(source: Path) -> int:
    """Checks SOURCE, keeps a copy of the current database next to it, then copies SOURCE over it. The API must be
    stopped: a server still holding the old file open would keep serving (and writing) the old data."""
    result = integrity(source)
    if result != "ok":
        print(f"Refusing to restore: {result}", file=sys.stderr)
        return 1
    live = live_path()
    if live.is_file() and live.stat().st_size > 0:
        keep = live.with_name(f"{live.name}.pre-restore-{_stamp()}")
        copy_database(live, keep)
        print(f"Kept the current database as {keep}")
    copy_database(source, live, source_at_rest=True)
    result = integrity(live)
    if result != "ok":
        print(f"Restored database failed its integrity check: {result}", file=sys.stderr)
        return 1
    print(f"Restored {source} into {live} (integrity ok). Starting the API runs any newer migrations on it.")
    return 0


def pre_migrate() -> int:
    """Run by the container entrypoint before `alembic upgrade head`: when the database exists and is behind the code,
    copy it to BACKUP_DIR first, so a failed or unwanted migration can be undone with deploy/restore.sh.
    A server database (Postgres) has no file to copy and keeps its own backups, so this step is skipped for it."""
    if not os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL).startswith(SQLITE_PREFIX):
        print("Pre-migration copy skipped: DATABASE_URL is a server database, which keeps its own backups.")
        return 0
    live = live_path()
    if not live.is_file() or live.stat().st_size == 0:
        return 0  # a fresh volume: the migrations build the schema from nothing
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # backend/, so `app` imports from any cwd
    from app.db import make_engine, schema_problem  # the app's settings checks run here, before any migration

    bind = make_engine(f"{SQLITE_PREFIX}{live}")
    try:
        if schema_problem(bind) is None:
            return 0
    finally:
        bind.dispose()
    folder = Path(os.environ.get("BACKUP_DIR", str(live.parent / "backups")))
    dest = folder / f"{PRE_MIGRATE_PREFIX}{_stamp()}.db"
    status = backup(dest)
    for old in sorted(folder.glob(f"{PRE_MIGRATE_PREFIX}*.db"))[:-KEEP_PRE_MIGRATE]:
        old.unlink()
    return status


def _stamp() -> str:
    return datetime.now(UTC).strftime("%Y%m%d-%H%M%S")


def main(argv: list[str]) -> int:
    commands = {"backup": backup, "check": check, "restore": restore}
    if argv[:1] == ["pre-migrate"] and len(argv) == 1:
        return pre_migrate()
    if len(argv) != 2 or argv[0] not in commands:
        print(__doc__, file=sys.stderr)
        return 2
    return commands[argv[0]](Path(argv[1]))


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
