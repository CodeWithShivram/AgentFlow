"""model credentials

Workspace model keys (Step 9.38, ADR-0082): `model_credentials` (provider, label, model, ordered
position, the key encrypted at rest, rest and test state; soft delete wipes the ciphertext), with
row-level security, and `llm_usage.credential_id`: the key that served each call.

Revision ID: 0044
Revises: 0043
Create Date: 2026-11-29 18:00:00.000000+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0044"
down_revision: str | None = "0043"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "model_credentials",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("provider", sa.String(length=32), nullable=False),
        sa.Column("label", sa.String(length=100), nullable=False),
        sa.Column("model", sa.String(length=200), nullable=False),
        sa.Column("encrypted_key", sa.Text(), nullable=True),
        sa.Column("key_hint", sa.String(length=8), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("enabled", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("cooldown_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error_code", sa.String(length=64), nullable=True),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("test_status", sa.String(length=16), nullable=True),
        sa.Column("test_error_code", sa.String(length=64), nullable=True),
        sa.Column("tested_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "provider IN ('gemini', 'anthropic', 'openai')",
            name=op.f("ck_model_credentials_provider_known"),
        ),
        sa.CheckConstraint(
            "(deleted_at IS NULL) = (encrypted_key IS NOT NULL)",
            name=op.f("ck_model_credentials_deleted_has_no_key"),
        ),
        sa.CheckConstraint(
            "test_status IS NULL OR test_status IN ('PENDING', 'OK', 'FAILED')",
            name=op.f("ck_model_credentials_test_status_known"),
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name=op.f("fk_model_credentials_created_by_user_id_users"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name=op.f("fk_model_credentials_workspace_id_workspaces"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_model_credentials")),
    )
    op.create_index(
        "ix_model_credentials_workspace_position",
        "model_credentials",
        ["workspace_id", "position"],
        unique=False,
    )
    op.add_column("llm_usage", sa.Column("credential_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        op.f("fk_llm_usage_credential_id_model_credentials"),
        "llm_usage",
        "model_credentials",
        ["credential_id"],
        ["id"],
    )
    op.execute("ALTER TABLE model_credentials ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE model_credentials FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY model_credentials_tenant ON model_credentials FOR ALL "
        "TO agentflow_rls_tenant USING (workspace_id IN (SELECT public.app_user_workspace_ids())) "
        "WITH CHECK (workspace_id IN (SELECT public.app_user_workspace_ids()))"
    )
    op.execute(
        "CREATE POLICY model_credentials_platform ON model_credentials FOR ALL "
        "TO agentflow_rls_platform USING (true) WITH CHECK (true)"
    )


def downgrade() -> None:
    op.execute("DROP POLICY model_credentials_platform ON model_credentials")
    op.execute("DROP POLICY model_credentials_tenant ON model_credentials")
    op.drop_constraint(
        op.f("fk_llm_usage_credential_id_model_credentials"), "llm_usage", type_="foreignkey"
    )
    op.drop_column("llm_usage", "credential_id")
    op.drop_index("ix_model_credentials_workspace_position", table_name="model_credentials")
    op.drop_table("model_credentials")
