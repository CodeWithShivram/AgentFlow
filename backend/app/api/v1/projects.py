"""Software project progress (ADR-0049, ADR-0051), under
/workspaces/{workspace_id}/workflows/{workflow_id}: workspace applications and integration runs.
VIEWERs read; only platform jobs write."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from app.api.deps import DbSession, workspace_role
from app.models import WorkspaceRole
from app.schemas.projects import (
    IntegrationResponse,
    PackageResponse,
    PreviewResponse,
    WorkspaceApplicationResponse,
)
from app.services import previews as preview_service
from app.services import progress as progress_service
from app.services import projects as service
from app.services.authorization import WorkspaceAccess

router = APIRouter(prefix="/workspaces/{workspace_id}/workflows/{workflow_id}", tags=["projects"])

Viewer = Annotated[WorkspaceAccess, Depends(workspace_role(WorkspaceRole.VIEWER))]
Admin = Annotated[WorkspaceAccess, Depends(workspace_role(WorkspaceRole.ADMIN))]
Member = Annotated[WorkspaceAccess, Depends(workspace_role(WorkspaceRole.MEMBER))]


@router.get("/integrations")
async def list_integrations(
    workflow_id: uuid.UUID, access: Viewer, session: DbSession
) -> list[IntegrationResponse]:
    """Integration gate runs, newest first (at most 100)."""
    return await service.list_integrations(session, access, workflow_id)


@router.get("/workspace-applications")
async def list_workspace_applications(
    workflow_id: uuid.UUID, access: Viewer, session: DbSession
) -> list[WorkspaceApplicationResponse]:
    """Accepted attempts applied (or not) to the project workspace, newest first."""
    return await service.list_applications(session, access, workflow_id)


@router.get("/packages")
async def list_packages(
    workflow_id: uuid.UUID, access: Viewer, session: DbSession
) -> list[PackageResponse]:
    """Packaging attempts, newest first. Download archives via the artifacts API."""
    return await service.list_packages(session, access, workflow_id)


@router.post("/packages", status_code=status.HTTP_202_ACCEPTED)
async def request_package(workflow_id: uuid.UUID, access: Admin, session: DbSession) -> Response:
    """Queues a package of the project's current commit (ADMIN). Labelled PARTIAL unless that
    commit passed the integration gate; verified projects are packaged automatically."""
    await service.request_partial_package(session, access, workflow_id)
    return Response(status_code=status.HTTP_202_ACCEPTED)


@router.post("/integrations/recheck", status_code=status.HTTP_202_ACCEPTED)
async def request_recheck(workflow_id: uuid.UUID, access: Member, session: DbSession) -> Response:
    """Re-runs a completed project's checks with the current check rules (ADR-0068). The run
    is listed with the integrations as a re-check; it never changes the project or its packages."""
    await service.request_recheck(session, access, workflow_id)
    return Response(status_code=status.HTTP_202_ACCEPTED)


@router.get("/progress")
async def get_progress(
    workflow_id: uuid.UUID, access: Viewer, session: DbSession
) -> progress_service.ProgressResponse:
    """Phase, weighted verified progress and a time-remaining range with its confidence."""
    return await progress_service.project_progress(session, access, workflow_id)


@router.get("/preview")
async def get_preview(
    workflow_id: uuid.UUID, access: Viewer, session: DbSession
) -> PreviewResponse | None:
    """The project's latest live preview (ADR-0078), or null."""
    return await preview_service.get_preview(session, access, workflow_id)


@router.post("/preview", status_code=status.HTTP_202_ACCEPTED)
async def start_preview(
    workflow_id: uuid.UUID, access: Member, session: DbSession
) -> PreviewResponse:
    """Starts a live preview of a web project whose build has stopped (MEMBER). It runs on this
    machine, isolated from the internet and the host, and stops by itself after 15 minutes."""
    return await preview_service.start_preview(session, access, workflow_id)


@router.delete("/preview")
async def stop_preview(
    workflow_id: uuid.UUID, access: Member, session: DbSession
) -> PreviewResponse | None:
    """Stops the project's live preview (MEMBER)."""
    return await preview_service.stop_preview(session, access, workflow_id)
