from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated

from fastapi import Depends
from sqlalchemy import DateTime, Engine, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.types import TypeDecorator

from app.config import settings

# backend/alembic.ini: the schema is built and changed only by the migrations in backend/migrations.
ALEMBIC_INI = Path(__file__).resolve().parent.parent / "alembic.ini"
# How long a SQLite write waits for another connection's write to finish before failing with "database is locked".
SQLITE_BUSY_TIMEOUT_MS = 5000


class Base(DeclarativeBase):
    pass


def as_utc(value: datetime | None) -> datetime | None:
    """The same instant in UTC; a naive time is taken as UTC (what the database stores)."""
    if value is None:
        return None
    return value.astimezone(UTC) if value.tzinfo else value.replace(tzinfo=UTC)


class UTCDateTime(TypeDecorator):
    """A timestamp that is always UTC and timezone-aware in Python.

    SQLite keeps no timezone, so a stored UTC time reads back naive; this marks it UTC again on every read. On write
    an aware value is converted to UTC and a naive one is taken as UTC. Postgres stores it as timestamptz."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect) -> datetime | None:
        return as_utc(value)

    def process_result_value(self, value: datetime | None, dialect) -> datetime | None:
        return as_utc(value)


def _sqlite_pragmas(dbapi_connection, _record) -> None:
    """Per connection, SQLite only: foreign keys (and so ON DELETE CASCADE / SET NULL) are enforced only when asked,
    every time. WAL lets readers run while one connection writes; busy_timeout makes a second writer wait instead of
    failing with "database is locked"."""
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute(f"PRAGMA busy_timeout={SQLITE_BUSY_TIMEOUT_MS}")
    cursor.close()


def make_engine(url: str) -> Engine:
    is_sqlite = url.startswith("sqlite")
    connect_args = {"check_same_thread": False} if is_sqlite else {}
    engine = create_engine(url, connect_args=connect_args, pool_pre_ping=True)
    if is_sqlite:
        event.listen(engine, "connect", _sqlite_pragmas)
    return engine


engine = make_engine(settings.database_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def schema_problem(bind: Engine) -> str | None:
    """None when the database is at the newest migration, else what is wrong and how to fix it."""
    from alembic.config import Config
    from alembic.runtime.migration import MigrationContext
    from alembic.script import ScriptDirectory

    heads = set(ScriptDirectory.from_config(Config(str(ALEMBIC_INI))).get_heads())
    with bind.connect() as conn:
        current = set(MigrationContext.configure(conn).get_current_heads())
    if current == heads:
        return None
    found = ", ".join(sorted(current)) or "no migration recorded"
    return (
        f"The database schema is not up to date (it is at {found}; this code needs {', '.join(sorted(heads))}). "
        "Back up the database, then run `alembic upgrade head` in backend/"
    )


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


DbSession = Annotated[Session, Depends(get_db)]
