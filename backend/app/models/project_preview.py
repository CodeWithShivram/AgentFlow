"""Live previews of web projects (Step 9.34, ADR-0078).

A person asks for one; a worker starts the app in an isolated container and records the port on
127.0.0.1 (RUNNING) or a fixed error code (FAILED). Previews stop when asked or when
`expires_at` passes (STOPPED).
"""

import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, ForeignKeyConstraint, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, created_at_column, str_enum, uuid_pk


class PreviewStatus(StrEnum):
    STARTING = "STARTING"
    RUNNING = "RUNNING"
    STOPPED = "STOPPED"
    FAILED = "FAILED"


ACTIVE_PREVIEW_STATUSES = (PreviewStatus.STARTING, PreviewStatus.RUNNING)


class ProjectPreview(Base):
    __tablename__ = "project_previews"
    __table_args__ = (
        ForeignKeyConstraint(
            ["workspace_id", "workflow_id"],
            ["workflows.workspace_id", "workflows.id"],
            ondelete="CASCADE",
            name="fk_project_previews_workflow",
        ),
        CheckConstraint("(status = 'RUNNING') = (port IS NOT NULL)", name="running_has_port"),
        CheckConstraint("(status = 'FAILED') = (error_code IS NOT NULL)", name="failed_has_code"),
        Index("ix_project_previews_workflow_created", "workflow_id", "created_at"),
        Index("ix_project_previews_status_expires", "status", "expires_at"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    workflow_id: Mapped[uuid.UUID]
    status: Mapped[PreviewStatus] = mapped_column(str_enum(PreviewStatus, "status"))
    port: Mapped[int | None]
    error_code: Mapped[str | None] = mapped_column(String(64))
    requested_by_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created_at_column()
    stopped_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
