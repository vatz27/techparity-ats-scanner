"""The daily cleanup: expired sessions and talent resumes, old Claude results, one process at a time."""

import threading
from datetime import timedelta

import pytest

from app import cleanup
from app.config import settings
from app.db import SessionLocal
from app.models import AiCache, HiringJob, TalentResume, User, UserSession, find_user_by_email, utcnow
from app.sessions import create_session_token
from tests.conftest import DEMO_ADMIN_EMAIL

STATS = {"ranked": 6, "strong": 2, "best_fit": 81}


def counts() -> dict[str, int]:
    with SessionLocal() as db:
        return {
            "sessions": db.query(UserSession).count(),
            "talent_resumes": db.query(TalentResume).count(),
            "ai_cache": db.query(AiCache).count(),
        }


def admin_jobs_stats() -> list[tuple]:
    with SessionLocal() as db:
        admin = find_user_by_email(db, DEMO_ADMIN_EMAIL)
        jobs = db.query(HiringJob).filter_by(owner_id=admin.id).all()
        return [(job.ranked, job.strong, job.best_fit) for job in jobs]


@pytest.fixture
def stale_rows(client):
    """One expired and one live row of each kind; the admin's jobs carry Suggested profiles numbers."""
    now = utcnow()
    with SessionLocal() as db:
        admin = find_user_by_email(db, DEMO_ADMIN_EMAIL)
        create_session_token(db, admin)
        create_session_token(db, admin)
        db.query(UserSession).filter_by(user_id=admin.id).first().expires_at = now - timedelta(minutes=1)
        db.query(TalentResume).filter_by(owner_id=admin.id).first().expires_at = now - timedelta(minutes=1)
        old = now - timedelta(days=settings.ai_cache_max_age_days + 1)
        db.add_all(
            [
                AiCache(key="old", kind="match", payload={}, created_at=old),
                AiCache(key="new", kind="match", payload={}, created_at=now),
            ]
        )
        for job in db.query(HiringJob).filter_by(owner_id=admin.id):
            for field, value in STATS.items():
                setattr(job, field, value)
        db.commit()
    return counts()


class TestRunCleanup:
    def test_deletes_only_what_is_expired_or_old(self, stale_rows):
        with SessionLocal() as db:
            removed = cleanup.run_cleanup(db)
        assert removed == {"sessions": 1, "talent_resumes": 1, "ai_cache": 1}
        assert counts() == {kind: stale_rows[kind] - 1 for kind in stale_rows}
        with SessionLocal() as db:
            assert db.get(AiCache, "new") is not None

    def test_a_purged_pool_forgets_its_jobs_profile_numbers(self, stale_rows):
        assert all(stats == tuple(STATS.values()) for stats in admin_jobs_stats())
        assert cleanup.run_once() is not None
        assert admin_jobs_stats() and all(stats == (None, None, None) for stats in admin_jobs_stats())

    def test_nothing_expired_changes_nothing(self, client):
        before = counts()
        with SessionLocal() as db:
            assert cleanup.run_cleanup(db) == {"sessions": 0, "talent_resumes": 0, "ai_cache": 0}
        assert counts() == before

    def test_a_failure_is_logged_not_raised(self, client, monkeypatch, caplog):
        def broken(_db):
            raise RuntimeError("database is locked")

        monkeypatch.setattr(cleanup, "run_cleanup", broken)
        assert cleanup.run_once() is None
        assert "Cleanup failed" in caplog.text

    def test_command_line_runs_one_pass(self, stale_rows):
        assert cleanup.main() == 0
        assert counts()["sessions"] == stale_rows["sessions"] - 1


class TestWorker:
    def test_runs_at_start_in_one_process_only(self, client, monkeypatch):
        ran = threading.Event()
        monkeypatch.setattr(cleanup, "run_once", ran.set)
        first, second = cleanup.CleanupWorker(24), cleanup.CleanupWorker(24)
        try:
            assert first.start()
            assert ran.wait(5)
            assert not second.start()  # the lock is held by the first
        finally:
            first.stop()
        assert second.start()  # stopping released it
        second.stop()

    def test_off_when_the_interval_is_zero(self):
        worker = cleanup.CleanupWorker(0)
        assert not worker.start()
        worker.stop()


def test_users_survive_cleanup(stale_rows):
    with SessionLocal() as db:
        before = db.query(User).count()
        cleanup.run_cleanup(db)
        assert db.query(User).count() == before
