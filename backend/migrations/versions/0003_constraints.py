"""Constraints and indexes.

- users: drop password_hash (unused since Google sign-in); is_member, recruiter_enabled (was is_recruiter) and
  job_seeker_enabled (was is_job_seeker) become NOT NULL with defaults; role is CHECKed.
- audits.resume_id gets its foreign key (ON DELETE SET NULL) and index, which add_new_columns could not add.
- CHECKs on the string "enum" columns: resumes.source, talent_resumes.status, hiring_jobs.status, skill_answers.answer.
- Indexes for the list queries (owner, newest first) and for the daily cleanup (expiry and age).

On SQLite each table change runs in batch mode (the table is copied into a new one), with foreign keys off; see env.py.

Revision ID: 0003_constraints
Revises: 0002_cleanup_data
Create Date: 2026-12-01
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_constraints"
down_revision: str | None = "0002_cleanup_data"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Frozen copies of the values in app.models, so this revision never changes with the app.
CHECKS = {
    "users": ("ck_users_role", "role", ("admin", "user")),
    "resumes": ("ck_resumes_source", "source", ("form", "upload", "paste", "linkedin", "sample", "copy")),
    "talent_resumes": (
        "ck_talent_resumes_status",
        "status",
        ("new", "shortlisted", "contacted", "interviewing", "rejected", "hired"),
    ),
    "hiring_jobs": ("ck_hiring_jobs_status", "status", ("Draft", "Open", "In Progress", "Completed")),
    "skill_answers": ("ck_skill_answers_answer", "answer", ("yes", "some", "no")),
}
INDEXES = (
    ("ix_audits_resume_id", "audits", ["resume_id"]),
    ("ix_audits_owner_id_updated_at", "audits", ["owner_id", "updated_at"]),
    ("ix_resumes_owner_id_updated_at", "resumes", ["owner_id", "updated_at"]),
    ("ix_hiring_jobs_owner_id_updated_at", "hiring_jobs", ["owner_id", "updated_at"]),
    ("ix_user_sessions_expires_at", "user_sessions", ["expires_at"]),
    ("ix_ai_cache_created_at", "ai_cache", ["created_at"]),
)


def _check(table: str) -> tuple[str, str]:
    name, column, values = CHECKS[table]
    return name, f"{column} IN ({', '.join(repr(value) for value in values)})"


def upgrade() -> None:
    with op.batch_alter_table("users") as batch:
        batch.drop_column("password_hash")
        batch.alter_column("is_member", existing_type=sa.Boolean(), nullable=False, server_default=sa.false())
        batch.alter_column(
            "is_recruiter",
            new_column_name="recruiter_enabled",
            existing_type=sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        )
        batch.alter_column(
            "is_job_seeker",
            new_column_name="job_seeker_enabled",
            existing_type=sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        )
        batch.create_check_constraint(*_check("users"))
    with op.batch_alter_table("audits") as batch:
        batch.create_foreign_key("fk_audits_resume_id_resumes", "resumes", ["resume_id"], ["id"], ondelete="SET NULL")
    for table in ("resumes", "talent_resumes", "hiring_jobs", "skill_answers"):
        with op.batch_alter_table(table) as batch:
            batch.create_check_constraint(*_check(table))
    for name, table, columns in INDEXES:
        op.create_index(name, table, columns)


def downgrade() -> None:
    for name, table, _columns in INDEXES:
        op.drop_index(name, table_name=table)
    for table in ("skill_answers", "hiring_jobs", "talent_resumes", "resumes"):
        with op.batch_alter_table(table) as batch:
            batch.drop_constraint(CHECKS[table][0], type_="check")
    with op.batch_alter_table("audits") as batch:
        batch.drop_constraint("fk_audits_resume_id_resumes", type_="foreignkey")
    with op.batch_alter_table("users") as batch:
        batch.drop_constraint(CHECKS["users"][0], type_="check")
        batch.alter_column(
            "job_seeker_enabled",
            new_column_name="is_job_seeker",
            existing_type=sa.Boolean(),
            nullable=True,
            server_default=None,
        )
        batch.alter_column(
            "recruiter_enabled",
            new_column_name="is_recruiter",
            existing_type=sa.Boolean(),
            nullable=True,
            server_default=None,
        )
        batch.alter_column("is_member", existing_type=sa.Boolean(), nullable=True, server_default=None)
        batch.add_column(sa.Column("password_hash", sa.String(255), nullable=False, server_default=""))
