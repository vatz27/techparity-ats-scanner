"""Employer access requests: a new account may ask for the employer side, and an admin approves or declines it.

- users.employer_requested_at: when the open request was made; NULL when there is none.
- users.employer_company: the company the user said they hire for.

Revision ID: 0005_employer_requests
Revises: 0004_job_openings
Create Date: 2026-12-09
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005_employer_requests"
down_revision: str | None = "0004_job_openings"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("users") as batch:
        batch.add_column(sa.Column("employer_requested_at", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column("employer_company", sa.String(length=160), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("users") as batch:
        batch.drop_column("employer_company")
        batch.drop_column("employer_requested_at")
