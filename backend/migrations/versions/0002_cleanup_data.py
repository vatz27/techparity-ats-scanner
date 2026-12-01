"""Data cleanup before the constraints of 0003, replacing the old startup backfills.

- Trial end dates for accounts made before trials existed (bootstrap_accounts did this once per database, marked by
  the app_settings row internal.expiry_backfilled, which goes now that Alembic records what ran).
- NULL membership and side flags get their defaults (is_recruiter was never backfilled before).
- audit_versions.changes stored as the JSON text 'null' becomes SQL NULL.
- Each job's jd_text is recomputed from its jd_html (refresh_jd_texts did this at every startup).
- Values outside the allowed lists get a safe default, and rows whose parent is gone are removed or unlinked, so the
  CHECK constraints and enforced foreign keys of 0003 hold for every existing row.

Every count is logged. The downgrade changes nothing: the old schema accepts the cleaned data.

Revision ID: 0002_cleanup_data
Revises: 0001_baseline
Create Date: 2026-12-01
"""

import logging
from collections.abc import Sequence
from datetime import timedelta

import sqlalchemy as sa
from alembic import op

revision: str = "0002_cleanup_data"
down_revision: str | None = "0001_baseline"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

log = logging.getLogger("alembic.runtime.migration")

# Frozen copies of the values allowed by 0003 (and app.models), so this revision never changes with the app.
ROLES = ("admin", "user")
RESUME_SOURCES = ("form", "upload", "paste", "linkedin", "sample", "copy")
CANDIDATE_STATUSES = ("new", "shortlisted", "contacted", "interviewing", "rejected", "hired")
JOB_STATUSES = ("Draft", "Open", "In Progress", "Completed")
ANSWERS = ("yes", "some", "no")
DEFAULT_TRIAL_DAYS = 7
EXPIRY_BACKFILL_KEY = "internal.expiry_backfilled"

users = sa.table(
    "users",
    sa.column("id", sa.Integer()),
    sa.column("role", sa.String()),
    sa.column("created_at", sa.DateTime(timezone=True)),
    sa.column("expiry_date", sa.DateTime(timezone=True)),
    sa.column("is_member", sa.Boolean()),
    sa.column("is_recruiter", sa.Boolean()),
    sa.column("is_job_seeker", sa.Boolean()),
)
app_settings = sa.table("app_settings", sa.column("key", sa.String()), sa.column("value", sa.JSON()))
audits = sa.table("audits", sa.column("id", sa.Integer()), sa.column("owner_id", sa.Integer()), sa.column("resume_id"))
audit_versions = sa.table("audit_versions", sa.column("audit_id", sa.Integer()), sa.column("changes", sa.JSON()))
skill_answers = sa.table("skill_answers", sa.column("audit_id", sa.Integer()), sa.column("answer", sa.String()))
resumes = sa.table("resumes", sa.column("id", sa.Integer()), sa.column("owner_id"), sa.column("source", sa.String()))
hiring_jobs = sa.table(
    "hiring_jobs",
    sa.column("id", sa.Integer()),
    sa.column("owner_id", sa.Integer()),
    sa.column("status", sa.String()),
    sa.column("jd_html", sa.Text()),
    sa.column("jd_text", sa.Text()),
)
talent_resumes = sa.table(
    "talent_resumes",
    sa.column("owner_id", sa.Integer()),
    sa.column("job_id", sa.Integer()),
    sa.column("status", sa.String()),
)
user_sessions = sa.table("user_sessions", sa.column("user_id", sa.Integer()))
user_identities = sa.table("user_identities", sa.column("user_id", sa.Integer()))


def _run(label: str, statement) -> None:
    count = op.get_bind().execute(statement).rowcount
    log.info("%s: %d row(s)", label, count)


def _backfill_trial_ends(bind: sa.Connection) -> None:
    if bind.scalar(sa.select(app_settings.c.key).where(app_settings.c.key == EXPIRY_BACKFILL_KEY)) is not None:
        return  # done once already by the old startup code; an empty expiry since then is an admin's "no end date"
    stored = bind.scalar(sa.select(app_settings.c.value).where(app_settings.c.key == "trial_days"))
    days = int(stored) if stored is not None else DEFAULT_TRIAL_DAYS
    rows = bind.execute(sa.select(users.c.id, users.c.created_at).where(users.c.expiry_date.is_(None))).all()
    for user_id, created_at in rows:
        bind.execute(
            sa.update(users).where(users.c.id == user_id).values(expiry_date=created_at + timedelta(days=days))
        )
    log.info("trial end dates backfilled: %d row(s)", len(rows))


def _refresh_jd_texts(bind: sa.Connection) -> None:
    # The converter the API saves jd_text with; recomputing here replaces the old every-startup refresh.
    from app.studio.text import html_to_text

    changed = 0
    for job_id, jd_html, jd_text in bind.execute(
        sa.select(hiring_jobs.c.id, hiring_jobs.c.jd_html, hiring_jobs.c.jd_text).where(hiring_jobs.c.jd_html != "")
    ):
        text = html_to_text(jd_html)
        if text != jd_text:
            bind.execute(sa.update(hiring_jobs).where(hiring_jobs.c.id == job_id).values(jd_text=text))
            changed += 1
    log.info("hiring_jobs.jd_text recomputed: %d row(s)", changed)


def _remove_orphans() -> None:
    user_ids = sa.select(users.c.id)
    audit_ids = sa.select(audits.c.id)
    for name, table, column in (
        ("user_sessions", user_sessions, user_sessions.c.user_id),
        ("user_identities", user_identities, user_identities.c.user_id),
        ("audits", audits, audits.c.owner_id),
        ("resumes", resumes, resumes.c.owner_id),
        ("hiring_jobs", hiring_jobs, hiring_jobs.c.owner_id),
        ("talent_resumes", talent_resumes, talent_resumes.c.owner_id),
    ):
        _run(f"{name} without a user deleted", sa.delete(table).where(column.not_in(user_ids)))
    for name, table in (("audit_versions", audit_versions), ("skill_answers", skill_answers)):
        _run(f"{name} without an audit deleted", sa.delete(table).where(table.c.audit_id.not_in(audit_ids)))
    _run(
        "audits.resume_id pointing at a missing resume unlinked",
        sa.update(audits)
        .where(audits.c.resume_id.is_not(None), audits.c.resume_id.not_in(sa.select(resumes.c.id)))
        .values(resume_id=None),
    )
    _run(
        "talent_resumes.job_id pointing at a missing job unlinked",
        sa.update(talent_resumes)
        .where(talent_resumes.c.job_id.is_not(None), talent_resumes.c.job_id.not_in(sa.select(hiring_jobs.c.id)))
        .values(job_id=None),
    )


def _fix_enum_values() -> None:
    _run("users.role reset to user", sa.update(users).where(users.c.role.not_in(ROLES)).values(role="user"))
    _run(
        "resumes.source reset to form",
        sa.update(resumes).where(resumes.c.source.not_in(RESUME_SOURCES)).values(source="form"),
    )
    _run(
        "talent_resumes.status reset to new",
        sa.update(talent_resumes).where(talent_resumes.c.status.not_in(CANDIDATE_STATUSES)).values(status="new"),
    )
    _run(
        "hiring_jobs.status reset to Draft",
        sa.update(hiring_jobs).where(hiring_jobs.c.status.not_in(JOB_STATUSES)).values(status="Draft"),
    )
    # An answer other than yes/some/no means nothing; the user can answer that requirement again.
    _run(
        "skill_answers with an unknown answer deleted",
        sa.delete(skill_answers).where(skill_answers.c.answer.not_in(ANSWERS)),
    )


def upgrade() -> None:
    bind = op.get_bind()
    _backfill_trial_ends(bind)
    _run("users.is_member NULL -> false", sa.update(users).where(users.c.is_member.is_(None)).values(is_member=False))
    _run(
        "users.is_recruiter NULL -> false",
        sa.update(users).where(users.c.is_recruiter.is_(None)).values(is_recruiter=False),
    )
    _run(
        "users.is_job_seeker NULL -> true",
        sa.update(users).where(users.c.is_job_seeker.is_(None)).values(is_job_seeker=True),
    )
    _run("internal app_settings rows deleted", sa.delete(app_settings).where(app_settings.c.key.like("internal.%")))
    _run(
        "audit_versions.changes JSON null -> SQL NULL",
        sa.update(audit_versions)
        .where(sa.cast(audit_versions.c.changes, sa.Text()) == "null")
        .values(changes=sa.null()),
    )
    _refresh_jd_texts(bind)
    _fix_enum_values()
    _remove_orphans()


def downgrade() -> None:
    pass
