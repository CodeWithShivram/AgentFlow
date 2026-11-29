"""Workspace model keys (Step 9.38, ADR-0082).

One row per key a workspace admin added: provider, label, the LiteLLM model it serves, its place
in the workspace's ordered list, and the key encrypted at rest (`app.llm.keys`). Workers rest a
key after a failover failure (`cooldown_until`, `last_error_code`) and record key tests.
Deleting a key wipes the ciphertext but keeps the row, so usage history still names it.
"""

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, created_at_column, updated_at_column, uuid_pk


class ModelCredential(Base):
    __tablename__ = "model_credentials"
    __table_args__ = (
        CheckConstraint("provider IN ('gemini', 'anthropic', 'openai')", name="provider_known"),
        CheckConstraint(
            "(deleted_at IS NULL) = (encrypted_key IS NOT NULL)", name="deleted_has_no_key"
        ),
        CheckConstraint(
            "test_status IS NULL OR test_status IN ('PENDING', 'OK', 'FAILED')",
            name="test_status_known",
        ),
        CheckConstraint(
            "job IS NULL OR job IN ('planning', 'building', 'fixing', 'reviewing')",
            name="job_known",
        ),
        Index("ix_model_credentials_workspace_position", "workspace_id", "position"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    provider: Mapped[str] = mapped_column(String(32))
    label: Mapped[str] = mapped_column(String(100))
    model: Mapped[str] = mapped_column(String(200))
    # "v1:" + base64(nonce || AES-GCM ciphertext); NULL once deleted.
    encrypted_key: Mapped[str | None] = mapped_column(Text)
    key_hint: Mapped[str] = mapped_column(String(8))
    position: Mapped[int]
    # The job this key serves (ADR-0083); NULL = every job.
    job: Mapped[str | None] = mapped_column(String(16))
    enabled: Mapped[bool] = mapped_column(default=True, server_default="true")
    cooldown_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error_code: Mapped[str | None] = mapped_column(String(64))
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    test_status: Mapped[str | None] = mapped_column(String(16))
    test_error_code: Mapped[str | None] = mapped_column(String(64))
    tested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
