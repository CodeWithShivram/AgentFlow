"""Usage and cost analytics (ADR-0041), under /workspaces/{workspace_id}/analytics.

VIEWERs and above read them, like a workflow's costs. Ranges default to the last 30 days and
span at most 366 days; rules live in app.services.analytics.
"""

import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import DbSession, workspace_role
from app.models import WorkspaceRole
from app.schemas.analytics import (
    CostBreakdownResponse,
    GroupBy,
    OverviewResponse,
    TokenBreakdownResponse,
    WorkflowAnalyticsResponse,
)
from app.schemas.metrics import MetricsResponse
from app.services import analytics as service
from app.services import build_quality as build_quality_service
from app.services import metrics as metrics_service
from app.services.authorization import WorkspaceAccess

router = APIRouter(prefix="/workspaces/{workspace_id}/analytics", tags=["analytics"])

Viewer = Annotated[WorkspaceAccess, Depends(workspace_role(WorkspaceRole.VIEWER))]
Start = Annotated[
    datetime | None, Query(alias="from", description="Start (inclusive), with a time zone.")
]
End = Annotated[
    datetime | None, Query(alias="to", description="End (exclusive), with a time zone.")
]
Limit = Annotated[int, Query(ge=1, le=500)]
TimeZone = Annotated[
    str | None,
    Query(alias="tz", max_length=64, description="IANA zone that cuts days for group_by=day."),
]


@router.get("/overview")
async def overview(
    access: Viewer, session: DbSession, start: Start = None, end: End = None
) -> OverviewResponse:
    """Model calls, tokens and costs in the range, with how many workflows and agents used them."""
    return await service.overview(session, access, service.resolve_range(start, end))


@router.get("/costs")
async def costs(
    access: Viewer,
    session: DbSession,
    group_by: GroupBy = "workflow",
    workflow_id: uuid.UUID | None = None,
    start: Start = None,
    end: End = None,
    limit: Limit = 100,
    time_zone: TimeZone = None,
) -> CostBreakdownResponse:
    """Calls, tokens and costs per group; actual, estimated and mock costs stay apart."""
    return await service.costs(
        session,
        access,
        service.resolve_range(start, end),
        group_by,
        workflow_id=workflow_id,
        limit=limit,
        time_zone=service.resolve_time_zone(time_zone),
    )


@router.get("/tokens")
async def tokens(
    access: Viewer,
    session: DbSession,
    group_by: GroupBy = "workflow",
    workflow_id: uuid.UUID | None = None,
    start: Start = None,
    end: End = None,
    limit: Limit = 100,
    time_zone: TimeZone = None,
) -> TokenBreakdownResponse:
    """Calls and tokens per group; days are cut in `tz` (UTC by default)."""
    return await service.tokens(
        session,
        access,
        service.resolve_range(start, end),
        group_by,
        workflow_id=workflow_id,
        limit=limit,
        time_zone=service.resolve_time_zone(time_zone),
    )


@router.get("/agents")
async def agents(
    access: Viewer, session: DbSession, start: Start = None, end: End = None, limit: Limit = 100
) -> CostBreakdownResponse:
    """Per agent; calls no agent made are grouped as "platform" by purpose."""
    return await service.costs(
        session, access, service.resolve_range(start, end), "agent", workflow_id=None, limit=limit
    )


@router.get("/metrics")
async def metrics(
    access: Viewer, session: DbSession, start: Start = None, end: End = None
) -> MetricsResponse:
    """Latency, retry and failure metrics (ADR-0043): each rate with its numerator and
    denominator, each distribution with its sample count; null when nothing was measured."""
    return await metrics_service.metrics(session, access, service.resolve_range(start, end))


@router.get("/builds")
async def build_quality(
    access: Viewer,
    session: DbSession,
    days: Annotated[int, Query(ge=1, le=366)] = 30,
) -> build_quality_service.BuildQualityResponse:
    """How often software projects passed their checks the first time, and the fix rounds the
    others needed, per stack (ADR-0083). Rates carry numerator and denominator."""
    return await build_quality_service.build_quality(session, access, days)


@router.get("/workflows/{workflow_id}")
async def workflow(
    workflow_id: uuid.UUID, access: Viewer, session: DbSession, limit: Limit = 100
) -> WorkflowAnalyticsResponse:
    """One workflow's whole history by task, agent and model."""
    return await service.workflow(session, access, workflow_id, limit)
