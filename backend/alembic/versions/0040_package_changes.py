"""package changes

Adds `project_packages.changes` (Step 9.24, ADR-0069): for change projects, the files added,
changed and removed against the files the project started from (its base's verified commit).

Revision ID: 0040
Revises: 0039
Create Date: 2026-11-28 16:10:00.000000+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0040"
down_revision: str | None = "0039"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "project_packages",
        sa.Column(
            "changes", postgresql.JSONB(none_as_null=True, astext_type=sa.Text()), nullable=True
        ),
    )


def downgrade() -> None:
    op.drop_column("project_packages", "changes")
