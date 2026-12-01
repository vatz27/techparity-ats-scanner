"""Job openings: employers post jobs to job seekers, who apply with a Resume builder resume.

- hiring_jobs: posted and show_company, NOT NULL, default true (existing jobs stay as they were: posted, company shown;
  only Open, unexpired jobs ever show to job seekers).
- talent_resumes.status may be "applied" (the CHECK is rebuilt with it).
- job_applications: one row per seeker and job, linking the job, the seeker, the resume they chose and the candidate
  pool row it became.

On SQLite each table change runs in batch mode (the table is copied into a new one), with foreign keys off; see env.py.

Revision ID: 0004_job_openings
Revises: 0003_constraints
Create Date: 2026-12-01
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004_job_openings"
down_revision: str | None = "0003_constraints"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Frozen copies of the values in app.models, so this revision never changes with the app.
STATUS_CHECK = "ck_talent_resumes_status"
OLD_STATUSES = ("new", "shortlisted", "contacted", "interviewing", "rejected", "hired")
NEW_STATUSES = ("new", "applied", "shortlisted", "contacted", "interviewing", "rejected", "hired")


def _status_in(values: tuple[str, ...]) -> str:
    return f"status IN ({', '.join(repr(value) for value in values)})"


def _set_status_check(values: tuple[str, ...]) -> None:
    with op.batch_alter_table("talent_resumes") as batch:
        batch.drop_constraint(STATUS_CHECK, type_="check")
        batch.create_check_constraint(STATUS_CHECK, _status_in(values))


def upgrade() -> None:
    with op.batch_alter_table("hiring_jobs") as batch:
        batch.add_column(sa.Column("posted", sa.Boolean(), nullable=False, server_default=sa.true()))
        batch.add_column(sa.Column("show_company", sa.Boolean(), nullable=False, server_default=sa.true()))
    _set_status_check(NEW_STATUSES)
    op.create_table(
        "job_applications",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("job_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("resume_id", sa.Integer(), nullable=True),
        sa.Column("talent_resume_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["job_id"], ["hiring_jobs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["resume_id"], ["resumes.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["talent_resume_id"], ["talent_resumes.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("job_id", "user_id", name="uq_job_applications_job_user"),
    )
    op.create_index("ix_job_applications_job_id", "job_applications", ["job_id"])
    op.create_index("ix_job_applications_user_id", "job_applications", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_job_applications_user_id", table_name="job_applications")
    op.drop_index("ix_job_applications_job_id", table_name="job_applications")
    op.drop_table("job_applications")
    # Applicants go back to "new", the only status the old CHECK has for someone nobody has acted on yet.
    op.execute("UPDATE talent_resumes SET status = 'new' WHERE status = 'applied'")
    _set_status_check(OLD_STATUSES)
    with op.batch_alter_table("hiring_jobs") as batch:
        batch.drop_column("show_company")
        batch.drop_column("posted")
