"""model key jobs

Per-job models (Step 9.39, ADR-0083): `model_credentials.job`, the job a workspace key serves
(planning, building, fixing, reviewing); NULL keeps serving every job.

Revision ID: 0045
Revises: 0044
Create Date: 2026-11-29 21:00:00.000000+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0045"
down_revision: str | None = "0044"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("model_credentials", sa.Column("job", sa.String(length=16), nullable=True))
    op.create_check_constraint(
        op.f("ck_model_credentials_job_known"),
        "model_credentials",
        "job IS NULL OR job IN ('planning', 'building', 'fixing', 'reviewing')",
    )


def downgrade() -> None:
    op.drop_constraint(op.f("ck_model_credentials_job_known"), "model_credentials", type_="check")
    op.drop_column("model_credentials", "job")
