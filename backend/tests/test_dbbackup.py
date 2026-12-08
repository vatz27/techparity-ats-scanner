"""scripts/dbbackup.py: the online backup, check and restore used by deploy/backup.sh, deploy/restore.sh and the
container entrypoint (which backs up before a pending migration)."""

import sqlite3

import pytest

from scripts import dbbackup
from tests.test_migrations import migrate


def make_db(path, rows: int = 3) -> None:
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("CREATE TABLE notes (id INTEGER PRIMARY KEY, body TEXT)")
    conn.executemany("INSERT INTO notes (body) VALUES (?)", [(f"note {i}",) for i in range(rows)])
    conn.commit()
    conn.close()


def count(path) -> int:
    conn = sqlite3.connect(path)
    try:
        return conn.execute("SELECT COUNT(*) FROM notes").fetchone()[0]
    finally:
        conn.close()


@pytest.fixture
def live(tmp_path, monkeypatch):
    path = tmp_path / "data" / "techparity.db"
    path.parent.mkdir()
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{path}")
    monkeypatch.delenv("BACKUP_DIR", raising=False)
    return path


class TestBackup:
    def test_copies_rows_still_in_the_wal_while_a_writer_holds_the_database(self, live, tmp_path):
        make_db(live)
        writer = sqlite3.connect(live)
        writer.execute("PRAGMA wal_autocheckpoint=0")  # keep the next row in the WAL file only
        writer.execute("INSERT INTO notes (body) VALUES ('in the wal')")
        writer.commit()
        try:
            assert dbbackup.main(["backup", str(tmp_path / "copy.db")]) == 0
        finally:
            writer.close()
        assert count(tmp_path / "copy.db") == 4
        assert dbbackup.integrity(tmp_path / "copy.db") == "ok"

    def test_the_copy_is_one_self_contained_file_that_a_read_only_folder_can_serve(self, live, tmp_path):
        make_db(live)
        folder = tmp_path / "readonly"
        assert dbbackup.main(["backup", str(folder / "copy.db")]) == 0
        conn = sqlite3.connect(folder / "copy.db")
        assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "delete"
        conn.close()
        folder.chmod(0o555)  # as restore.sh mounts it: SQLite can't create a -shm or -wal file beside it
        try:
            assert dbbackup.integrity(folder / "copy.db") == "ok"
            assert dbbackup.main(["restore", str(folder / "copy.db")]) == 0
        finally:
            folder.chmod(0o755)
        assert count(live) == 3

    def test_never_overwrites_an_existing_file(self, live, tmp_path):
        make_db(live)
        (tmp_path / "copy.db").write_text("keep me")
        assert dbbackup.main(["backup", str(tmp_path / "copy.db")]) == 1
        assert (tmp_path / "copy.db").read_text() == "keep me"

    def test_fails_without_a_database(self, live, tmp_path):
        assert dbbackup.main(["backup", str(tmp_path / "copy.db")]) == 1
        assert not (tmp_path / "copy.db").exists()

    def test_refuses_a_database_url_that_is_not_sqlite(self, monkeypatch, tmp_path):
        monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://user:secret@db/techparity")
        with pytest.raises(SystemExit, match="not a SQLite file \\(postgresql\\+psycopg\\)"):
            dbbackup.main(["backup", str(tmp_path / "copy.db")])


class TestCheck:
    def test_ok_for_a_good_database_and_1_for_garbage_or_a_missing_file(self, tmp_path):
        make_db(tmp_path / "good.db")
        (tmp_path / "bad.db").write_bytes(b"not a database" * 100)
        assert dbbackup.main(["check", str(tmp_path / "good.db")]) == 0
        assert dbbackup.main(["check", str(tmp_path / "bad.db")]) == 1
        assert dbbackup.main(["check", str(tmp_path / "missing.db")]) == 1
        assert not (tmp_path / "missing.db").exists()


class TestRestore:
    def test_replaces_the_live_database_and_keeps_the_old_one(self, live, tmp_path):
        make_db(live, rows=10)
        make_db(tmp_path / "backup.db", rows=2)
        assert dbbackup.main(["restore", str(tmp_path / "backup.db")]) == 0
        assert count(live) == 2
        kept = list(live.parent.glob("techparity.db.pre-restore-*"))
        assert len(kept) == 1 and count(kept[0]) == 10

    def test_refuses_a_damaged_backup_and_leaves_the_live_database_alone(self, live, tmp_path):
        make_db(live, rows=10)
        (tmp_path / "backup.db").write_bytes(b"garbage" * 1000)
        assert dbbackup.main(["restore", str(tmp_path / "backup.db")]) == 1
        assert count(live) == 10
        assert not list(live.parent.glob("*.pre-restore-*"))

    def test_into_an_empty_volume(self, live, tmp_path):
        make_db(tmp_path / "backup.db", rows=2)
        assert dbbackup.main(["restore", str(tmp_path / "backup.db")]) == 0
        assert count(live) == 2


class TestPreMigrate:
    def test_skips_a_server_database(self, monkeypatch, tmp_path, capsys):
        monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://user@db.example/skora")
        monkeypatch.setenv("BACKUP_DIR", str(tmp_path / "backups"))
        assert dbbackup.main(["pre-migrate"]) == 0
        assert "skipped" in capsys.readouterr().out
        assert not (tmp_path / "backups").exists()

    def test_does_nothing_on_a_fresh_volume(self, live):
        assert dbbackup.main(["pre-migrate"]) == 0
        assert not live.exists() and not (live.parent / "backups").exists()

    def test_does_nothing_when_the_schema_is_current(self, live):
        migrate(live)
        assert dbbackup.main(["pre-migrate"]) == 0
        assert not (live.parent / "backups").exists()

    def test_backs_up_a_database_that_is_behind_and_keeps_the_newest_five(self, live, monkeypatch):
        migrate(live, "0001_baseline")
        backups = live.parent / "backups"
        backups.mkdir()
        for day in range(1, 7):
            (backups / f"pre-migrate-2026010{day}-000000.db").write_text("old")
        assert dbbackup.main(["pre-migrate"]) == 0
        kept = sorted(p.name for p in backups.glob("pre-migrate-*.db"))
        assert len(kept) == dbbackup.KEEP_PRE_MIGRATE
        assert kept[0] == "pre-migrate-20260103-000000.db"
        assert dbbackup.integrity(backups / kept[-1]) == "ok"

    def test_uses_backup_dir_when_set(self, live, tmp_path, monkeypatch):
        migrate(live, "0001_baseline")
        monkeypatch.setenv("BACKUP_DIR", str(tmp_path / "elsewhere"))
        assert dbbackup.main(["pre-migrate"]) == 0
        assert len(list((tmp_path / "elsewhere").glob("pre-migrate-*.db"))) == 1


def test_usage_errors_exit_2(capsys):
    assert dbbackup.main([]) == 2
    assert dbbackup.main(["restore"]) == 2
    assert dbbackup.main(["pre-migrate", "extra"]) == 2
    assert "python scripts/dbbackup.py backup DEST" in capsys.readouterr().err
