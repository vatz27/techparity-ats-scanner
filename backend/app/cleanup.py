"""Daily housekeeping: deletes expired sign-in sessions, talent resumes past their retention date, and cached Claude
results older than AI_CACHE_MAX_AGE_DAYS (they hold quotes from resumes and are never read once the prompt changes).

The API runs it once at startup and then every CLEANUP_INTERVAL_HOURS, in one process per machine: the worker that
holds a file lock runs it, the others skip it. Every delete is idempotent, so two machines running it at once only
repeat work. `python -m app.cleanup` runs it once, for cron or by hand.
"""

import fcntl
import hashlib
import logging
import tempfile
import threading
from datetime import timedelta
from pathlib import Path
from typing import TextIO

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.config import settings
from app.db import SessionLocal
from app.models import AiCache, TalentResume, UserSession, clear_profile_stats, utcnow

log = logging.getLogger(__name__)

SECONDS_PER_HOUR = 3600
STOP_TIMEOUT_SECONDS = 5


def purge_expired_talent(db: Session) -> int:
    """Retention: deletes talent resumes past expires_at, in every owner's pool, and forgets those owners' Suggested
    profiles numbers. Does not commit. Returns how many were deleted."""
    now = utcnow()
    owners = set(db.scalars(select(TalentResume.owner_id).where(TalentResume.expires_at < now).distinct()))
    if not owners:
        return 0
    deleted = db.execute(delete(TalentResume).where(TalentResume.expires_at < now)).rowcount
    clear_profile_stats(db, owners)
    return deleted


def run_cleanup(db: Session) -> dict[str, int]:
    """One cleanup pass. Commits. Returns how many rows each kind lost."""
    now = utcnow()
    oldest_cache = now - timedelta(days=settings.ai_cache_max_age_days)
    removed = {
        "sessions": db.execute(delete(UserSession).where(UserSession.expires_at < now)).rowcount,
        "talent_resumes": purge_expired_talent(db),
        "ai_cache": db.execute(delete(AiCache).where(AiCache.created_at < oldest_cache)).rowcount,
    }
    db.commit()
    return removed


def run_once() -> dict[str, int] | None:
    """A cleanup pass in its own session. A failure is logged, never raised: the next pass tries again."""
    try:
        with SessionLocal() as db:
            removed = run_cleanup(db)
    except Exception:
        log.exception("Cleanup failed; it runs again at the next interval")
        return None
    log.info("Cleanup removed %s", removed)
    return removed


def _lock_path() -> Path:
    # One lock per database, so a test or e2e server never blocks the dev server's cleanup.
    digest = hashlib.sha256(settings.database_url.encode()).hexdigest()[:16]
    return Path(tempfile.gettempdir()) / f"techparity-cleanup-{digest}.lock"


class CleanupWorker:
    """Runs a cleanup pass now and then every `interval_hours` on a daemon thread, in at most one process."""

    def __init__(self, interval_hours: float) -> None:
        self.interval_seconds = interval_hours * SECONDS_PER_HOUR
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._lock: TextIO | None = None

    def _take_lock(self) -> bool:
        handle = _lock_path().open("w")
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            handle.close()
            return False
        self._lock = handle
        return True

    def start(self) -> bool:
        """True when this process runs the cleanup; False when it is turned off or another process has it."""
        if self.interval_seconds <= 0:
            return False
        if not self._take_lock():
            log.info("Cleanup runs in another process")
            return False
        self._thread = threading.Thread(target=self._loop, name="daily-cleanup", daemon=True)
        self._thread.start()
        return True

    def _loop(self) -> None:
        while not self._stop.is_set():
            run_once()
            self._stop.wait(self.interval_seconds)

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=STOP_TIMEOUT_SECONDS)
        if self._lock is not None:
            self._lock.close()  # closing the file releases the lock
            self._lock = None


def main() -> int:
    """`python -m app.cleanup`: one pass; exit status 1 when it failed."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    return 0 if run_once() is not None else 1


if __name__ == "__main__":
    raise SystemExit(main())
