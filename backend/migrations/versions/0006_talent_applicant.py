"""Candidate pool rows are linked to the job seeker they came from, and an email no longer identifies a person.

- talent_resumes.applicant_id: the Skora user behind the row, one row per applicant in a pool (unique per owner).
  Existing rows are linked when an application created them and only one seeker ever applied into them; a seeker with
  several such rows in one pool keeps the link on the newest. Every other row stays unlinked, as an upload is.
- uq_talent_owner_email goes: an agency's address is on every resume it sends, and a seeker can type anyone's address.

On SQLite the table changes run in batch mode (the table is copied into a new one), with foreign keys off; see env.py.

Revision ID: 0006_talent_applicant
Revises: 0005_employer_requests
Create Date: 2026-12-16
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006_talent_applicant"
down_revision: str | None = "0005_employer_requests"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

LINK_APPLICANTS = """
UPDATE talent_resumes SET applicant_id = (
    SELECT MIN(a.user_id) FROM job_applications a WHERE a.talent_resume_id = talent_resumes.id
)
WHERE origin = 'Applicant' AND id IN (
    SELECT talent_resume_id FROM job_applications WHERE talent_resume_id IS NOT NULL
    GROUP BY talent_resume_id HAVING COUNT(DISTINCT user_id) = 1
)
"""
KEEP_NEWEST_LINK = """
UPDATE talent_resumes SET applicant_id = NULL
WHERE applicant_id IS NOT NULL AND id NOT IN (
    SELECT MAX(id) FROM talent_resumes WHERE applicant_id IS NOT NULL GROUP BY owner_id, applicant_id
)
"""
# The old constraint allows one row per email: later rows lose the email column, never the row (resume_text keeps it).
CLEAR_REPEATED_EMAILS = """
UPDATE talent_resumes SET email = NULL
WHERE email IS NOT NULL AND id NOT IN (
    SELECT MIN(id) FROM talent_resumes WHERE email IS NOT NULL GROUP BY owner_id, email
)
"""


def upgrade() -> None:
    with op.batch_alter_table("talent_resumes") as batch:
        batch.add_column(sa.Column("applicant_id", sa.Integer(), nullable=True))
        batch.create_foreign_key(
            "fk_talent_resumes_applicant_id_users", "users", ["applicant_id"], ["id"], ondelete="SET NULL"
        )
        batch.drop_constraint("uq_talent_owner_email", type_="unique")
    op.execute(LINK_APPLICANTS)
    op.execute(KEEP_NEWEST_LINK)
    with op.batch_alter_table("talent_resumes") as batch:
        batch.create_unique_constraint("uq_talent_owner_applicant", ["owner_id", "applicant_id"])


def downgrade() -> None:
    op.execute(CLEAR_REPEATED_EMAILS)
    with op.batch_alter_table("talent_resumes") as batch:
        batch.drop_constraint("uq_talent_owner_applicant", type_="unique")
        batch.drop_constraint("fk_talent_resumes_applicant_id_users", type_="foreignkey")
        batch.drop_column("applicant_id")
        batch.create_unique_constraint("uq_talent_owner_email", ["owner_id", "email"])
