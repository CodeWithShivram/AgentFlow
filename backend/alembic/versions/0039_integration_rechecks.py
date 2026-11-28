"""integration rechecks

Adds `project_integrations.purpose` (Step 9.23, ADR-0068): "gate" runs decide a project's
status; "recheck" runs re-run a completed project's checks and never change it. The update
guard now also freezes `purpose`, so a run can never switch kinds.

Revision ID: 0039
Revises: 0038
Create Date: 2026-11-28 15:40:00.000000+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0039"
down_revision: str | None = "0038"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _guard(columns: str) -> str:
    return f"""
        CREATE OR REPLACE FUNCTION project_integrations_guard_update() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            IF OLD.status <> 'RUNNING'
               OR ({", ".join(f"NEW.{c}" for c in columns.split())})
                  IS DISTINCT FROM
                  ({", ".join(f"OLD.{c}" for c in columns.split())}) THEN
                RAISE EXCEPTION 'project_integrations rows are finished once'
                    USING ERRCODE = 'restrict_violation';
            END IF;
            RETURN NEW;
        END;
        $$
        """


FROZEN_0033 = "id workspace_id workflow_id head_sha stack_profile created_at"


def upgrade() -> None:
    op.add_column(
        "project_integrations",
        sa.Column(
            "purpose", sa.String(length=16), server_default=sa.text("'gate'"), nullable=False
        ),
    )
    op.create_check_constraint(
        op.f("ck_project_integrations_purpose_known"),
        "project_integrations",
        "purpose IN ('gate', 'recheck')",
    )
    op.execute(_guard(f"{FROZEN_0033} purpose"))


def downgrade() -> None:
    # Re-checks would otherwise read as gate runs, which decide a project's status.
    op.execute("DELETE FROM project_integrations WHERE purpose = 'recheck'")
    op.execute(_guard(FROZEN_0033))
    op.drop_constraint(
        op.f("ck_project_integrations_purpose_known"), "project_integrations", type_="check"
    )
    op.drop_column("project_integrations", "purpose")
