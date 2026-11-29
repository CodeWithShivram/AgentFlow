"""Live previews of web projects (Step 9.34, ADR-0078): people ask for one, a worker runs it.

The API only records the request and writes the outbox row; it never calls Docker. A workflow has
at most one active preview (the workflow lock serialises requests) and a workspace at most
`MAX_ACTIVE_PER_WORKSPACE`; every preview stops on its own after `PREVIEW_TTL`.
"""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.models import (
    ACTIVE_PREVIEW_STATUSES,
    PreviewStatus,
    ProjectPreview,
    Workflow,
    WorkflowKind,
    WorkflowStatus,
)
from app.schemas.projects import PreviewResponse
from app.services import workflows as workflow_service
from app.services.authorization import WorkspaceAccess
from app.workflows import engine

PREVIEW_TTL = timedelta(minutes=15)
MAX_ACTIVE_PER_WORKSPACE = 3
WEB_PROFILE = "python-3.12-web"
PREVIEW_PROFILES = frozenset({WEB_PROFILE, "node-24-react"})
PREVIEWABLE = frozenset({WorkflowStatus.COMPLETED, WorkflowStatus.BLOCKED, WorkflowStatus.PAUSED})


class PreviewNotAvailableError(AppError):
    status_code = 409
    code = "PREVIEW_NOT_AVAILABLE"
    message = "A live preview is available for web projects once their build has stopped."


class PreviewLimitError(AppError):
    status_code = 409
    code = "PREVIEW_LIMIT_REACHED"
    message = "This workspace already has the most live previews running. Stop one first."


def to_response(preview: ProjectPreview) -> PreviewResponse:
    running = preview.status == PreviewStatus.RUNNING and preview.port is not None
    return PreviewResponse(
        id=preview.id,
        status=preview.status.value,
        url=f"http://127.0.0.1:{preview.port}/" if running else None,
        error_code=preview.error_code,
        expires_at=preview.expires_at,
        created_at=preview.created_at,
        stopped_at=preview.stopped_at,
    )


def _previewable(workflow: Workflow) -> bool:
    profile = (workflow.project_spec or {}).get("stack_profile")
    return (
        workflow.kind == WorkflowKind.SOFTWARE_PROJECT
        and profile in PREVIEW_PROFILES
        and workflow.status in PREVIEWABLE
    )


async def _latest(session: AsyncSession, workflow: Workflow) -> ProjectPreview | None:
    return (
        await session.scalars(
            select(ProjectPreview)
            .where(
                ProjectPreview.workspace_id == workflow.workspace_id,
                ProjectPreview.workflow_id == workflow.id,
            )
            .order_by(ProjectPreview.created_at.desc(), ProjectPreview.id)
            .limit(1)
        )
    ).first()


async def get_preview(
    session: AsyncSession, access: WorkspaceAccess, workflow_id: uuid.UUID
) -> PreviewResponse | None:
    workflow = await workflow_service.get_workflow(session, access, workflow_id)
    latest = await _latest(session, workflow)
    return to_response(latest) if latest else None


async def start_preview(
    session: AsyncSession,
    access: WorkspaceAccess,
    workflow_id: uuid.UUID,
    *,
    now: datetime | None = None,
) -> PreviewResponse:
    workflow = await workflow_service.lock_for_change(session, access, workflow_id, None)
    if not _previewable(workflow):
        raise PreviewNotAvailableError(details={"status": workflow.status.value})
    latest = await _latest(session, workflow)
    if latest is not None and latest.status in ACTIVE_PREVIEW_STATUSES:
        return to_response(latest)  # already starting or running
    active = await session.scalar(
        select(func.count())
        .select_from(ProjectPreview)
        .where(
            ProjectPreview.workspace_id == workflow.workspace_id,
            ProjectPreview.status.in_(ACTIVE_PREVIEW_STATUSES),
        )
    )
    if (active or 0) >= MAX_ACTIVE_PER_WORKSPACE:
        raise PreviewLimitError()
    preview = ProjectPreview(
        id=uuid.uuid4(),
        workspace_id=workflow.workspace_id,
        workflow_id=workflow.id,
        status=PreviewStatus.STARTING,
        requested_by_user_id=access.user_id,
        expires_at=(now or datetime.now(UTC)) + PREVIEW_TTL,
    )
    session.add(preview)
    await session.flush()
    engine.request_preview(session, workflow, preview.id, start=True)
    await session.commit()
    return to_response(preview)


async def stop_preview(
    session: AsyncSession,
    access: WorkspaceAccess,
    workflow_id: uuid.UUID,
    *,
    now: datetime | None = None,
) -> PreviewResponse | None:
    workflow = await workflow_service.lock_for_change(session, access, workflow_id, None)
    active = list(
        await session.scalars(
            select(ProjectPreview).where(
                ProjectPreview.workspace_id == workflow.workspace_id,
                ProjectPreview.workflow_id == workflow.id,
                ProjectPreview.status.in_(ACTIVE_PREVIEW_STATUSES),
            )
        )
    )
    moment = now or datetime.now(UTC)
    for preview in active:
        preview.status = PreviewStatus.STOPPED
        preview.port = None
        preview.stopped_at = moment
        engine.request_preview(session, workflow, preview.id, start=False)
    await session.commit()
    latest = await _latest(session, workflow)
    return to_response(latest) if latest else None
