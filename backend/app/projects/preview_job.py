"""Live preview jobs (Step 9.34, ADR-0078): claim -> start the containers outside any
transaction -> finish. A preview stopped while it was starting is torn down by the start job
itself; expired previews are stopped by the worker's minute sweep."""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.execution import outbox
from app.models import (
    ACTIVE_PREVIEW_STATUSES,
    PreviewStatus,
    ProjectPreview,
    Workflow,
)
from app.projects.workspace import ProjectWorkspaces, WorkspaceError

START_CONSUMER = "project.preview_start"
STOP_CONSUMER = "project.preview_stop"


@dataclass(frozen=True)
class PreviewJob:
    preview_id: uuid.UUID
    project_path: Path
    stack_profile: str


def _lock(session: Session, preview_id: uuid.UUID) -> ProjectPreview | None:
    return session.scalars(
        select(ProjectPreview).where(ProjectPreview.id == preview_id).with_for_update()
    ).first()


def claim_start(
    session: Session,
    workspaces: ProjectWorkspaces,
    *,
    event_id: uuid.UUID,
    workspace_id: uuid.UUID,
    workflow_id: uuid.UUID,
    preview_id: uuid.UUID,
    now: datetime | None = None,
) -> PreviewJob | str:
    if not outbox.record_consumed(session, event_id=event_id, consumer=START_CONSUMER):
        session.rollback()
        return "duplicate"
    preview = _lock(session, preview_id)
    if (
        preview is None
        or preview.workspace_id != workspace_id
        or preview.workflow_id != workflow_id
        or preview.status != PreviewStatus.STARTING
    ):
        session.commit()
        return "stale"
    workflow = session.get(Workflow, workflow_id)
    if preview.expires_at <= (now or datetime.now(UTC)) or workflow is None or workflow.deleted_at:
        _end(preview, PreviewStatus.STOPPED, now)
        session.commit()
        return "stale"
    try:
        project = workspaces.project_path(workspace_id, workflow_id)
        if not project.is_dir():
            raise WorkspaceError("WORKSPACE_MISSING")
    except WorkspaceError:
        _end(preview, PreviewStatus.FAILED, now, error_code="WORKSPACE_MISSING")
        session.commit()
        return "failed"
    session.commit()
    profile = str((workflow.project_spec or {}).get("stack_profile"))
    return PreviewJob(preview_id=preview_id, project_path=project, stack_profile=profile)


def finish_start(
    session: Session,
    preview_id: uuid.UUID,
    *,
    port: int | None,
    error_code: str | None,
    now: datetime | None = None,
) -> str:
    """Records the outcome. Returns "running", "failed", or "stopped" when the preview was
    stopped (or expired) meanwhile: the caller then removes the containers it started."""
    preview = _lock(session, preview_id)
    if preview is None or preview.status != PreviewStatus.STARTING:
        session.commit()
        return "stopped"
    if port is not None:
        preview.status = PreviewStatus.RUNNING
        preview.port = port
        session.commit()
        return "running"
    _end(preview, PreviewStatus.FAILED, now, error_code=error_code or "PREVIEW_START_FAILED")
    session.commit()
    return "failed"


def claim_stop(session: Session, *, event_id: uuid.UUID) -> bool:
    """True the first time a stop event is consumed (the containers are then removed)."""
    if not outbox.record_consumed(session, event_id=event_id, consumer=STOP_CONSUMER):
        session.rollback()
        return False
    session.commit()
    return True


def stop_expired(session: Session, *, now: datetime | None = None) -> list[uuid.UUID]:
    """Marks every active preview past `expires_at` as STOPPED; returns their ids."""
    moment = now or datetime.now(UTC)
    ids = list(
        session.scalars(
            update(ProjectPreview)
            .where(
                ProjectPreview.status.in_(ACTIVE_PREVIEW_STATUSES),
                ProjectPreview.expires_at <= moment,
            )
            .values(status=PreviewStatus.STOPPED, port=None, stopped_at=moment)
            .returning(ProjectPreview.id)
        )
    )
    session.commit()
    return ids


def _end(
    preview: ProjectPreview,
    status: PreviewStatus,
    now: datetime | None,
    *,
    error_code: str | None = None,
) -> None:
    preview.status = status
    preview.port = None
    preview.error_code = error_code
    preview.stopped_at = now or datetime.now(UTC)
