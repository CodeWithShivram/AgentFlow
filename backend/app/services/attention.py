"""Why a software project needs a person, or has stalled (Step 9.37, ADR-0081).

`reasons` is pure: fixed codes from stored state, shown by the project list and page with the
action that moves the project on. `STALLED` is the only inferred one: a project that is planning
or running with nothing in flight (no queued or running task, no unpublished outbox row, no
running check) and no recorded activity for `STALL_AFTER`. The recovery sweep normally resends
lost work within minutes, so a stall that long means a person should look.
"""

import uuid
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    AnalysisStatus,
    HumanIntervention,
    IntegrationStatus,
    InterventionStatus,
    OutboxEvent,
    OutboxStatus,
    PlanStatus,
    ProjectIntegration,
    TaskStatus,
    Workflow,
    WorkflowEvent,
    WorkflowKind,
    WorkflowStatus,
    WorkflowTask,
)
from app.services.authorization import WorkspaceAccess

W = WorkflowStatus
STALL_AFTER = timedelta(minutes=15)
ACTIVE = frozenset(
    {W.PENDING, W.PLANNING, W.AWAITING_APPROVAL, W.READY, W.RUNNING, W.PAUSED, W.BLOCKED}
)
IN_FLIGHT = frozenset(
    {TaskStatus.QUEUED, TaskStatus.IN_PROGRESS, TaskStatus.SUBMITTED, TaskStatus.VERIFYING}
)
NEEDS_PEOPLE = frozenset({TaskStatus.ESCALATED, TaskStatus.BLOCKED, TaskStatus.FAILED})
SUMMARY_LIMIT = 200

# Fixed codes, in the order they are shown.
OPEN_REQUESTS = "OPEN_REQUESTS"
PLANNING_FAILED = "PLANNING_FAILED"
QUESTIONS = "QUESTIONS"
PLAN_READY = "PLAN_READY"
APPROVAL_NEEDED = "APPROVAL_NEEDED"
READY_TO_START = "READY_TO_START"
NO_AGENT = "NO_AGENT"
TASKS_NEED_PEOPLE = "TASKS_NEED_PEOPLE"
PAUSED = "PAUSED"
BLOCKED = "BLOCKED"
STALLED = "STALLED"


@dataclass(frozen=True)
class Activity:
    """What a project has going on, from stored rows."""

    open_requests: int = 0
    unassigned_ready: int = 0
    tasks_need_people: int = 0
    in_flight: int = 0
    pending_outbox: int = 0
    running_checks: int = 0
    last_activity: datetime | None = None


def reasons(workflow: Workflow, activity: Activity, now: datetime) -> list[str]:
    """Why the project needs a person (pure). While "Build it for me" is on, steps it takes by
    itself (confirming, approving, starting) are not reasons."""
    status = workflow.status
    if status not in ACTIVE:
        return []
    autopilot = workflow.autopilot_user_id is not None
    found: list[str] = []
    if activity.open_requests:
        found.append(OPEN_REQUESTS)
    if status == W.PLANNING:
        if (
            workflow.analysis_status == AnalysisStatus.FAILED
            or workflow.plan_status == PlanStatus.FAILED
        ):
            found.append(PLANNING_FAILED)
        elif (
            workflow.analysis_status == AnalysisStatus.READY
            and workflow.plan_status == PlanStatus.NOT_REQUESTED
        ):
            found.append(QUESTIONS)
        elif workflow.plan_status == PlanStatus.READY and not autopilot:
            found.append(PLAN_READY)
    if status == W.AWAITING_APPROVAL and not autopilot:
        found.append(APPROVAL_NEEDED)
    if status == W.READY and not autopilot:
        found.append(READY_TO_START)
    if status == W.RUNNING:
        if activity.unassigned_ready:
            found.append(NO_AGENT)
        if activity.tasks_need_people:
            found.append(TASKS_NEED_PEOPLE)
    if status == W.PAUSED:
        found.append(PAUSED)
    if status == W.BLOCKED:
        found.append(BLOCKED)
    if not found and _stalled(workflow, activity, now):
        found.append(STALLED)
    return found


def _stalled(workflow: Workflow, activity: Activity, now: datetime) -> bool:
    working = workflow.status == W.RUNNING or (
        workflow.status == W.PLANNING
        and (
            workflow.analysis_status == AnalysisStatus.PENDING
            or workflow.plan_status == PlanStatus.PENDING
        )
    )
    idle = not (activity.in_flight or activity.pending_outbox or activity.running_checks)
    last = activity.last_activity or workflow.updated_at
    return working and idle and last is not None and now - last > STALL_AFTER


async def activities(
    session: AsyncSession, workspace_id: uuid.UUID, workflow_ids: list[uuid.UUID]
) -> dict[uuid.UUID, Activity]:
    """Activity per project, in a few grouped queries (scoped to the workspace)."""
    if not workflow_ids:
        return {}
    counts: dict[uuid.UUID, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    tasks = await session.execute(
        select(
            WorkflowTask.workflow_id,
            WorkflowTask.status,
            WorkflowTask.assigned_agent_id.is_(None),
            func.count(),
        )
        .where(
            WorkflowTask.workspace_id == workspace_id,
            WorkflowTask.workflow_id.in_(workflow_ids),
            WorkflowTask.removed_at.is_(None),
        )
        .group_by(
            WorkflowTask.workflow_id, WorkflowTask.status, WorkflowTask.assigned_agent_id.is_(None)
        )
    )
    for workflow_id, status, unassigned, count in tasks.all():
        if status in IN_FLIGHT:
            counts[workflow_id]["in_flight"] += count
        if status in NEEDS_PEOPLE:
            counts[workflow_id]["tasks_need_people"] += count
        if status == TaskStatus.READY and unassigned:
            counts[workflow_id]["unassigned_ready"] += count
    grouped = (
        (
            "open_requests",
            HumanIntervention.workflow_id,
            HumanIntervention.workspace_id,
            HumanIntervention.status == InterventionStatus.OPEN,
        ),
        (
            "pending_outbox",
            OutboxEvent.workflow_id,
            OutboxEvent.workspace_id,
            OutboxEvent.status.in_([OutboxStatus.PENDING, OutboxStatus.PROCESSING]),
        ),
        (
            "running_checks",
            ProjectIntegration.workflow_id,
            ProjectIntegration.workspace_id,
            ProjectIntegration.status == IntegrationStatus.RUNNING,
        ),
    )
    for key, workflow_column, workspace_column, condition in grouped:
        rows = await session.execute(
            select(workflow_column, func.count())
            .where(
                workspace_column == workspace_id,
                workflow_column.in_(workflow_ids),
                condition,
            )
            .group_by(workflow_column)
        )
        for row_workflow_id, count in rows.all():
            if row_workflow_id is not None:
                counts[row_workflow_id][key] = count
    last = dict(
        (
            await session.execute(
                select(WorkflowEvent.workflow_id, func.max(WorkflowEvent.created_at))
                .where(
                    WorkflowEvent.workspace_id == workspace_id,
                    WorkflowEvent.workflow_id.in_(workflow_ids),
                )
                .group_by(WorkflowEvent.workflow_id)
            )
        ).all()
    )
    return {
        workflow_id: Activity(**counts.get(workflow_id, {}), last_activity=last.get(workflow_id))
        for workflow_id in workflow_ids
    }


async def project_reasons(session: AsyncSession, workflow: Workflow) -> list[str]:
    activity = (await activities(session, workflow.workspace_id, [workflow.id]))[workflow.id]
    return reasons(workflow, activity, datetime.now(UTC))


async def workspace_summary(session: AsyncSession, access: WorkspaceAccess) -> dict[str, list[str]]:
    """{workflow id: reasons} for the workspace's active software projects that have any."""
    workflows = list(
        (
            await session.execute(
                select(Workflow)
                .where(
                    Workflow.workspace_id == access.workspace_id,
                    Workflow.kind == WorkflowKind.SOFTWARE_PROJECT,
                    Workflow.deleted_at.is_(None),
                    Workflow.status.in_(ACTIVE),
                )
                .order_by(Workflow.created_at.desc())
                .limit(SUMMARY_LIMIT)
            )
        ).scalars()
    )
    found = await activities(session, access.workspace_id, [w.id for w in workflows])
    now = datetime.now(UTC)
    summary = {str(w.id): reasons(w, found[w.id], now) for w in workflows}
    return {key: value for key, value in summary.items() if value}
