"""project previews

Live previews of web projects (Step 9.34, ADR-0078): `project_previews`, one row per preview a
person asked for, with the port on 127.0.0.1 while RUNNING. Row-level security as for other
workspace-owned tables.

Revision ID: 0043
Revises: 0042
Create Date: 2026-11-29 10:00:00.000000+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0043"
down_revision: str | None = "0042"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "project_previews",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("workflow_id", sa.Uuid(), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "STARTING",
                "RUNNING",
                "STOPPED",
                "FAILED",
                name="status",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("port", sa.Integer(), nullable=True),
        sa.Column("error_code", sa.String(length=64), nullable=True),
        sa.Column("requested_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("stopped_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "(status = 'RUNNING') = (port IS NOT NULL)",
            name=op.f("ck_project_previews_running_has_port"),
        ),
        sa.CheckConstraint(
            "(status = 'FAILED') = (error_code IS NOT NULL)",
            name=op.f("ck_project_previews_failed_has_code"),
        ),
        sa.ForeignKeyConstraint(
            ["requested_by_user_id"],
            ["users.id"],
            name=op.f("fk_project_previews_requested_by_user_id_users"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "workflow_id"],
            ["workflows.workspace_id", "workflows.id"],
            name="fk_project_previews_workflow",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name=op.f("fk_project_previews_workspace_id_workspaces"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_project_previews")),
    )
    op.create_index(
        "ix_project_previews_workflow_created",
        "project_previews",
        ["workflow_id", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_project_previews_status_expires",
        "project_previews",
        ["status", "expires_at"],
        unique=False,
    )
    op.execute("ALTER TABLE project_previews ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE project_previews FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY project_previews_tenant ON project_previews FOR ALL "
        "TO agentflow_rls_tenant USING (workspace_id IN (SELECT public.app_user_workspace_ids())) "
        "WITH CHECK (workspace_id IN (SELECT public.app_user_workspace_ids()))"
    )
    op.execute(
        "CREATE POLICY project_previews_platform ON project_previews FOR ALL "
        "TO agentflow_rls_platform USING (true) WITH CHECK (true)"
    )


def downgrade() -> None:
    op.execute("DROP POLICY project_previews_platform ON project_previews")
    op.execute("DROP POLICY project_previews_tenant ON project_previews")
    op.drop_index("ix_project_previews_status_expires", table_name="project_previews")
    op.drop_index("ix_project_previews_workflow_created", table_name="project_previews")
    op.drop_table("project_previews")
