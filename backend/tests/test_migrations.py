"""The schema: Alembic migrations match the models, legacy data is cleaned on upgrade, startup refuses an old
schema, and SQLite enforces foreign keys and the CHECK constraints."""

from datetime import datetime, timedelta
from typing import get_args

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError

from app.db import ALEMBIC_INI, Base, SessionLocal, engine, make_engine, schema_problem
from app.hiring_schemas import JobStatus
from app.main import app
from app.models import (
    ANSWERS,
    CANDIDATE_STATUSES,
    JOB_STATUSES,
    RESUME_SOURCES,
    ROLES,
    Audit,
    Resume,
    Role,
    TalentResume,
    find_user_by_email,
)
from app.resume_schemas import ResumeSource
from app.schemas import AnswerIn
from app.talent_schemas import CandidateStatus
from tests.test_talent import make_recruiter, txt, upload


def migrate(path, revision: str = "head", *, down: bool = False) -> None:
    """Runs the real migrations (env.py included) against the SQLite file at `path`."""
    config = Config(str(ALEMBIC_INI))
    config.attributes["configure_logger"] = False
    bind = create_engine(f"sqlite:///{path}")
    with bind.connect() as conn:
        config.attributes["connection"] = conn
        (command.downgrade if down else command.upgrade)(config, revision)
    bind.dispose()


def run_sql(path, *statements: str) -> None:
    bind = create_engine(f"sqlite:///{path}")
    with bind.begin() as conn:
        for statement in statements:
            conn.execute(text(statement))
    bind.dispose()


def rows(path, query: str) -> list[tuple]:
    bind = create_engine(f"sqlite:///{path}")
    with bind.connect() as conn:
        found = [tuple(row) for row in conn.execute(text(query))]
    bind.dispose()
    return found


def check_names(bind) -> dict[str, set[str]]:
    inspector = inspect(bind)
    return {t: {c["name"] for c in inspector.get_check_constraints(t)} for t in inspector.get_table_names()}


class TestMigrationsMatchTheModels:
    def test_upgrade_head_builds_the_models_schema(self, tmp_path):
        migrate(tmp_path / "migrated.db")
        migrated = create_engine(f"sqlite:///{tmp_path / 'migrated.db'}")
        with migrated.connect() as conn:
            context = MigrationContext.configure(conn, opts={"compare_type": True})
            assert compare_metadata(context, Base.metadata) == []
        # compare_metadata skips CHECK constraints, so compare those by name.
        models = create_engine(f"sqlite:///{tmp_path / 'models.db'}")
        Base.metadata.create_all(models)
        expected = check_names(models)
        assert {t: names for t, names in check_names(migrated).items() if t != "alembic_version"} == expected
        assert expected["users"] == {"ck_users_role"} and expected["talent_resumes"] == {"ck_talent_resumes_status"}

    def test_downgrade_to_the_baseline_and_back(self, tmp_path):
        path = tmp_path / "roundtrip.db"
        migrate(path)
        migrate(path, "0001_baseline", down=True)
        columns = {c["name"] for c in inspect(create_engine(f"sqlite:///{path}")).get_columns("users")}
        assert {"password_hash", "is_recruiter", "is_job_seeker"} <= columns
        migrate(path)
        assert schema_problem(create_engine(f"sqlite:///{path}")) is None

    @pytest.mark.parametrize(
        ("values", "literal"),
        [
            (ROLES, tuple(Role)),
            (RESUME_SOURCES, get_args(ResumeSource)),
            (CANDIDATE_STATUSES, get_args(CandidateStatus)),
            (JOB_STATUSES, get_args(JobStatus)),
            (ANSWERS, get_args(AnswerIn.model_fields["answer"].annotation)),
        ],
    )
    def test_check_constraints_allow_exactly_what_the_api_accepts(self, values, literal):
        assert tuple(values) == tuple(literal)


class TestLegacyDataIsCleaned:
    """A database as the old startup code left it, migrated from the baseline."""

    def legacy_db(self, tmp_path, marker: bool):
        path = tmp_path / "legacy.db"
        migrate(path, "0001_baseline")
        old = "'2026-01-01 09:00:00.000000'"
        statements = [
            "INSERT INTO users (id, name, email, password_hash, role, is_active, created_at, is_member, expiry_date,"
            f" is_recruiter, is_job_seeker) VALUES (1, 'Old', 'old@example.com', '$2b$12$hash', 'user', 1, {old},"
            " NULL, NULL, NULL, NULL)",
            "INSERT INTO users (id, name, email, password_hash, role, is_active, created_at, is_member, is_recruiter,"
            f" is_job_seeker) VALUES (2, 'Odd', 'odd@example.com', '', 'superuser', 1, {old}, 1, 1, 0)",
            f"INSERT INTO app_settings (key, value, updated_at) VALUES ('trial_days', '10', {old})",
            f"INSERT INTO audits (id, owner_id, title, created_at, updated_at, resume_id) VALUES (1, 1, 'A', {old},"
            f" {old}, 99)",
            'INSERT INTO audit_versions (audit_id, "index", note, jd_text, resume_text, metrics, created_at, changes)'
            f" VALUES (1, 0, 'Initial scan', 'jd', 'cv', '{{}}', {old}, 'null')",
            'INSERT INTO audit_versions (audit_id, "index", note, jd_text, resume_text, metrics, created_at, changes)'
            f" VALUES (1, 1, 'Edit', 'jd', 'cv', '{{}}', {old}, '[{{\"source\": \"checkin\"}}]')",
            "INSERT INTO skill_answers (audit_id, requirement_id, label, answer, created_at) VALUES"
            f" (1, 'r1', 'Python', 'maybe', {old}), (1, 'r2', 'Go', 'yes', {old})",
            "INSERT INTO hiring_jobs (id, owner_id, role, country, status, jd_html, jd_text, enhanced, created_at,"
            f" updated_at) VALUES (1, 2, 'Dev', 'India', 'Paused', '<p>One</p><p>Two</p>', 'OneTwo', 0, {old}, {old})",
            "INSERT INTO talent_resumes (owner_id, name, email, file_name, origin, resume_text, total_years, status,"
            f" notes, consent_at, created_at, expires_at, job_id) VALUES (2, 'C', 'c@example.com', 'c.txt', 'Upload',"
            f" 'cv', 1.0, 'ghosted', '', {old}, {old}, {old}, 7)",
            f"INSERT INTO user_sessions (token_hash, user_id, created_at, expires_at, last_seen_at) VALUES ('t', 42,"
            f" {old}, {old}, {old})",
        ]
        if marker:
            statements.append(
                "INSERT INTO app_settings (key, value, updated_at)"
                f" VALUES ('internal.expiry_backfilled', 'true', {old})"
            )
        run_sql(path, *statements)
        migrate(path)
        return path

    def test_upgrade_cleans_and_constrains_old_rows(self, tmp_path):
        path = self.legacy_db(tmp_path, marker=False)
        [old, odd] = rows(
            path, "SELECT is_member, recruiter_enabled, job_seeker_enabled, role, expiry_date FROM users ORDER BY id"
        )
        assert old[:4] == (0, 0, 1, "user")
        assert datetime.fromisoformat(old[4]) == datetime(2026, 1, 1, 9) + timedelta(days=10)  # trial_days setting
        assert odd[:4] == (1, 1, 0, "user")
        assert rows(path, "SELECT key FROM app_settings") == [("trial_days",)]
        assert rows(path, 'SELECT changes IS NULL FROM audit_versions ORDER BY "index"') == [(1,), (0,)]
        assert rows(path, "SELECT requirement_id FROM skill_answers") == [("r2",)]
        assert rows(path, "SELECT status, jd_text FROM hiring_jobs") == [("Draft", "One\nTwo")]
        assert rows(path, "SELECT status, job_id FROM talent_resumes") == [("new", None)]
        assert rows(path, "SELECT resume_id FROM audits") == [(None,)]
        assert rows(path, "SELECT count(*) FROM user_sessions") == [(0,)]
        assert rows(path, "PRAGMA foreign_key_check") == []
        columns = {c["name"] for c in inspect(create_engine(f"sqlite:///{path}")).get_columns("users")}
        assert "password_hash" not in columns

    def test_trial_ends_are_backfilled_only_once(self, tmp_path):
        # The old startup code already backfilled this database: an empty expiry is an admin's "no end date".
        path = self.legacy_db(tmp_path, marker=True)
        assert rows(path, "SELECT expiry_date FROM users WHERE id = 1") == [(None,)]
        assert rows(path, "SELECT key FROM app_settings") == [("trial_days",)]


class TestJobOpeningsMigration:
    """0004: a database at 0003 with data keeps every row; jobs become posted with the company shown."""

    TABLES = ("users", "resumes", "hiring_jobs", "talent_resumes", "audits", "audit_versions")

    def at_0003(self, tmp_path):
        path = tmp_path / "jobs.db"
        migrate(path, "0003_constraints")
        now = "'2026-11-01 09:00:00.000000'"
        run_sql(
            path,
            "INSERT INTO users (id, name, email, role, is_active, created_at, is_member, recruiter_enabled,"
            f" job_seeker_enabled) VALUES (1, 'Emp', 'emp@example.com', 'user', 1, {now}, 0, 1, 0),"
            f" (2, 'Seeker', 'seek@example.com', 'user', 1, {now}, 0, 0, 1)",
            "INSERT INTO resumes (id, owner_id, title, source, data, ats_score, completeness, open_to_employers,"
            f" created_at, updated_at) VALUES (1, 2, 'CV', 'form', '{{}}', 0, 0, 0, {now}, {now})",
            "INSERT INTO hiring_jobs (id, owner_id, role, country, status, jd_html, jd_text, enhanced, created_at,"
            f" updated_at) VALUES (1, 1, 'Dev', 'India', 'Open', '<p>JD</p>', 'JD', 0, {now}, {now})",
            "INSERT INTO talent_resumes (owner_id, name, email, file_name, origin, resume_text, total_years, status,"
            f" notes, consent_at, created_at, expires_at, job_id) VALUES (1, 'C', 'c@example.com', 'c.txt', 'Upload',"
            f" 'cv', 1.0, 'shortlisted', '', {now}, {now}, {now}, 1)",
        )
        return path

    def counts(self, path) -> dict[str, int]:
        return {table: rows(path, f"SELECT count(*) FROM {table}")[0][0] for table in self.TABLES}

    def test_upgrade_keeps_every_row_and_checks_clean(self, tmp_path):
        path = self.at_0003(tmp_path)
        before = self.counts(path)
        migrate(path)
        assert self.counts(path) == before
        assert rows(path, "PRAGMA integrity_check") == [("ok",)]
        assert rows(path, "PRAGMA foreign_key_check") == []
        assert rows(path, "SELECT posted, show_company FROM hiring_jobs") == [(1, 1)]
        assert rows(path, "SELECT status, job_id FROM talent_resumes") == [("shortlisted", 1)]
        run_sql(
            path,
            "UPDATE talent_resumes SET status = 'applied'",
            "INSERT INTO job_applications (job_id, user_id, resume_id, talent_resume_id, created_at)"
            " VALUES (1, 2, 1, 1, '2026-12-01 09:00:00.000000')",
        )
        assert rows(path, "SELECT count(*) FROM job_applications") == [(1,)]

    def test_downgrade_turns_applicants_back_to_new(self, tmp_path):
        path = self.at_0003(tmp_path)
        migrate(path)
        run_sql(path, "UPDATE talent_resumes SET status = 'applied'")
        migrate(path, "0003_constraints", down=True)
        assert rows(path, "SELECT status FROM talent_resumes") == [("new",)]
        assert "job_applications" not in inspect(create_engine(f"sqlite:///{path}")).get_table_names()
        assert rows(path, "PRAGMA foreign_key_check") == []


class TestTalentApplicantMigration:
    """0006: pool rows an application created are linked to their seeker; an email may repeat in a pool."""

    def at_0005(self, tmp_path):
        path = tmp_path / "talent.db"
        migrate(path, "0005_employer_requests")
        now = "'2026-12-01 09:00:00.000000'"
        users = ", ".join(
            f"({i}, 'U{i}', 'u{i}@example.com', 'user', 1, {now}, 0, {int(i == 1)}, {int(i != 1)})" for i in range(1, 5)
        )
        people = ", ".join(
            f"({i}, 1, '{name}', {email}, 'f', '{origin}', 'cv {i}', 1.0, 'applied', 'n{i}', {now}, {now}, {now})"
            for i, name, email, origin in (
                (1, "Uploaded", "'up@example.com'", "Upload"),  # seeker 2 once applied over it
                (2, "Two", "'two@example.com'", "Applicant"),  # seeker 2's own rows, an old and a newer one
                (3, "Two again", "'two.b@example.com'", "Applicant"),
                (4, "Shared", "'shared@example.com'", "Applicant"),  # seekers 3 and 4 typed the same email
                (5, "No email", "NULL", "Applicant"),  # seeker 4
                (6, "Orphan", "'gone@example.com'", "Applicant"),  # its job, so its application, was deleted
            )
        )
        jobs = ", ".join(f"({i}, 1, 'Dev', 'India', 'Open', '', 'JD', 0, {now}, {now})" for i in range(1, 5))
        links = ((1, 2, 1), (2, 2, 2), (3, 2, 3), (1, 3, 4), (2, 4, 4), (3, 4, 5))
        applications = ", ".join(f"({job}, {seeker}, {row}, {now})" for job, seeker, row in links)
        run_sql(
            path,
            "INSERT INTO users (id, name, email, role, is_active, created_at, is_member, recruiter_enabled,"
            f" job_seeker_enabled) VALUES {users}",
            "INSERT INTO hiring_jobs (id, owner_id, role, country, status, jd_html, jd_text, enhanced, created_at,"
            f" updated_at) VALUES {jobs}",
            "INSERT INTO talent_resumes (id, owner_id, name, email, file_name, origin, resume_text, total_years,"
            f" status, notes, consent_at, created_at, expires_at) VALUES {people}",
            f"INSERT INTO job_applications (job_id, user_id, talent_resume_id, created_at) VALUES {applications}",
        )
        return path

    def test_upgrade_links_only_what_is_certain(self, tmp_path):
        path = self.at_0005(tmp_path)
        before = rows(path, "SELECT id, name, email, resume_text, notes FROM talent_resumes ORDER BY id")
        migrate(path)
        assert rows(path, "SELECT id, name, email, resume_text, notes FROM talent_resumes ORDER BY id") == before
        linked = dict(rows(path, "SELECT id, applicant_id FROM talent_resumes"))
        assert linked == {1: None, 2: None, 3: 2, 4: None, 5: 4, 6: None}
        assert rows(path, "SELECT count(*) FROM job_applications") == [(6,)]
        assert rows(path, "PRAGMA foreign_key_check") == []

    def test_downgrade_keeps_every_row(self, tmp_path):
        path = self.at_0005(tmp_path)
        migrate(path)
        run_sql(path, "UPDATE talent_resumes SET email = 'same@example.com' WHERE id IN (1, 3, 6)")
        migrate(path, "0005_employer_requests", down=True)
        kept = rows(path, "SELECT id, email FROM talent_resumes WHERE id IN (1, 3, 6) ORDER BY id")
        assert kept == [(1, "same@example.com"), (3, None), (6, None)]
        assert rows(path, "SELECT count(*) FROM talent_resumes") == [(6,)]
        migrate(path)
        assert schema_problem(create_engine(f"sqlite:///{path}")) is None


class TestStartup:
    def test_refuses_a_database_behind_the_migrations(self, client):
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM alembic_version"))
        assert "alembic upgrade head" in schema_problem(engine)
        with pytest.raises(RuntimeError, match="not up to date"), TestClient(app):
            pass

    def test_starts_on_a_current_database(self, client):
        assert schema_problem(engine) is None
        with TestClient(app) as started:
            assert started.get("/api/health").status_code == 200


class TestSqliteEnforcesTheSchema:
    def test_every_connection_turns_foreign_keys_and_wal_on(self, tmp_path):
        with make_engine(f"sqlite:///{tmp_path / 'p.db'}").connect() as conn:
            assert conn.exec_driver_sql("PRAGMA foreign_keys").scalar() == 1
            assert conn.exec_driver_sql("PRAGMA journal_mode").scalar() == "wal"
            assert conn.exec_driver_sql("PRAGMA busy_timeout").scalar() == 5000

    def test_deleting_a_recruiter_deletes_their_talent_pool(self, client, admin_headers):
        # User.talent_resumes leaves these rows to the database's ON DELETE CASCADE (passive_deletes).
        assert upload(client, make_recruiter(client, admin_headers), txt()).status_code == 200
        with SessionLocal() as db:
            sarah_id = find_user_by_email(db, "sarah@cyber.io").id
            assert db.query(TalentResume).filter_by(owner_id=sarah_id).count() == 1
        assert client.delete(f"/api/admin/users/{sarah_id}", headers=admin_headers).status_code == 204
        with SessionLocal() as db:
            assert db.query(TalentResume).filter_by(owner_id=sarah_id).count() == 0

    def test_a_deleted_resume_unlinks_its_audits(self, client):
        with SessionLocal() as db:
            sarah = find_user_by_email(db, "sarah@cyber.io")
            resume = db.query(Resume).filter_by(owner_id=sarah.id).first()
            audit = Audit(owner_id=sarah.id, title="Linked", resume_id=resume.id)
            db.add(audit)
            db.commit()
            db.execute(text("DELETE FROM resumes WHERE id = :id"), {"id": resume.id})
            db.commit()
            db.expire_all()
            assert db.get(Audit, audit.id).resume_id is None

    def test_a_status_outside_the_list_is_refused(self, client):
        with SessionLocal() as db:
            row = db.query(TalentResume).first()
            row.status = "ghosted"
            with pytest.raises(IntegrityError):
                db.commit()
