"""Workflow creation, reads and user-initiated transitions (ADR-0009).

Roles: VIEWER reads; MEMBER creates workflows and drives them; approving a plan
(AWAITING_APPROVAL -> READY) and unblocking (BLOCKED -> RUNNING) need ADMIN, because the
handoff separates approval permission from execution permission.
"""

import logging
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.execution import outbox
from app.models import (
    AnalysisStatus,
    IntegrationStatus,
    InterventionStatus,
    InterventionSubject,
    PlanStatus,
    ProjectIntegration,
    Workflow,
    WorkflowEvent,
    WorkflowEventType,
    WorkflowKind,
    WorkflowPlan,
    WorkflowStatus,
    WorkspaceRole,
)
from app.models.project_integration import GATE
from app.planning.dag import DagReport, analyse_plan
from app.planning.schema import PlanProposal
from app.projects.profiles import PROFILES
from app.repositories import agents as agents_repository
from app.repositories import workflows as repository
from app.schemas.flows import FlowsUpdateRequest
from app.schemas.workflows import (
    ChangeRequest,
    WorkflowCreateRequest,
    WorkflowResponse,
)
from app.services.authorization import InsufficientRoleError, WorkspaceAccess, role_at_least
from app.services.idempotency import IdempotencyService, NewRequest, StoredResponse
from app.services.transitions import (
    record_event,
    request_analysis,
    request_plan,
    transition_workflow,
)
from app.workflows import engine
from app.workflows.event_categories import EventCategory, event_types
from app.workflows.state_machine import Actor

logger = logging.getLogger("agentflow.workflows")

CREATE_OPERATION = "workflows.create"
CHANGE_OPERATION = "workflows.change"
W = WorkflowStatus
_ADMIN_TRANSITIONS = frozenset({(W.AWAITING_APPROVAL, W.READY), (W.BLOCKED, W.RUNNING)})
_PLAN_DECISIONS = {
    (W.AWAITING_APPROVAL, W.READY): "approve",
    (W.AWAITING_APPROVAL, W.PLANNING): "reject",
}


class WorkflowNotFoundError(AppError):
    status_code = 404
    code = "WORKFLOW_NOT_FOUND"
    message = "Workflow not found."


class ChangeNotAvailableError(AppError):
    status_code = 409
    code = "CHANGE_NOT_AVAILABLE"
    message = "Only a completed software project whose integration checks passed can be changed."


class FlowsNotEditableError(AppError):
    status_code = 409
    code = "FLOWS_NOT_EDITABLE"
    message = (
        "User flows can be edited on a web project before its build runs, or while it is paused "
        "or blocked."
    )


# Before the build runs, or while it is stopped; in-flight tasks were given the old flows.
FLOWS_EDITABLE_STATUSES = frozenset({W.PLANNING, W.AWAITING_APPROVAL, W.READY, W.PAUSED, W.BLOCKED})


async def update_ui_flows(
    session: AsyncSession,
    access: WorkspaceAccess,
    workflow_id: uuid.UUID,
    request: FlowsUpdateRequest,
) -> Workflow:
    """Replaces a web project's planned user flows (ADR-0070), under the workflow lock and
    revision. The browser check uses them on the next integration run."""
    workflow = await lock_for_change(session, access, workflow_id, request.revision)
    spec = dict(workflow.project_spec or {})
    profile = PROFILES.get(str(spec.get("stack_profile")))
    if (
        workflow.kind != WorkflowKind.SOFTWARE_PROJECT
        or profile is None
        or profile.preview is None
        or workflow.status not in FLOWS_EDITABLE_STATUSES
    ):
        raise FlowsNotEditableError(details={"status": workflow.status.value})
    spec["ui_flows"] = [flow.model_dump(mode="json", exclude_none=True) for flow in request.flows]
    workflow.project_spec = spec
    workflow.revision += 1
    record_event(
        session,
        workflow,
        WorkflowEventType.PROJECT_FLOWS_UPDATED,
        payload={"user_id": str(access.user_id), "flows": len(request.flows)},
    )
    await session.commit()
    return workflow


class WorkflowActiveError(AppError):
    status_code = 409
    code = "WORKFLOW_ACTIVE"
    message = (
        "Only finished, cancelled or not yet started workflows can be deleted. Cancel it first."
    )


# Statuses without any work in flight (ADR-0058); a check constraint enforces the same.
DELETABLE_STATUSES = frozenset({W.PENDING, W.COMPLETED, W.FAILED, W.CANCELLED})


class WorkflowRevisionConflictError(AppError):
    status_code = 409
    code = "WORKFLOW_REVISION_CONFLICT"
    message = "The workflow was changed by someone else. Reload it and try again."


class AnalysisNotRetryableError(AppError):
    status_code = 409
    code = "ANALYSIS_NOT_RETRYABLE"
    message = "The analysis can be requested again only after it failed, while planning."


# Analysis may be (re)requested only while the plan can still change.
_ANALYSIS_RETRY_STATUSES = frozenset({W.PLANNING, W.AWAITING_APPROVAL, W.READY})
_ANALYSIS_RETRYABLE = frozenset({AnalysisStatus.FAILED, AnalysisStatus.NOT_REQUESTED})


# Workflows whose remaining work may be replanned (ADR-0033).
REPLAN_STATUSES = frozenset({W.PAUSED, W.BLOCKED})


class ReplanNotAllowedError(AppError):
    status_code = 409
    code = "REPLAN_NOT_ALLOWED"
    message = (
        "Only a paused or blocked workflow with a ready analysis can be replanned, one draft "
        "at a time."
    )


class PlanNotRegeneratableError(AppError):
    status_code = 409
    code = "PLAN_NOT_REGENERATABLE"
    message = "A new plan draft needs a ready analysis, while planning, and no draft in progress."


class PlanDraftNotFoundError(AppError):
    status_code = 404
    code = "PLAN_DRAFT_NOT_FOUND"
    message = "Plan draft not found."


@dataclass(frozen=True)
class DraftPreview:
    draft: WorkflowPlan
    report: DagReport


@dataclass(frozen=True)
class CreatedWorkflow:
    status_code: int
    body: dict[str, Any]
    replayed: bool


def workflow_response(workflow: Workflow) -> WorkflowResponse:
    return WorkflowResponse.model_validate(workflow, from_attributes=True)


async def lock_for_change(
    session: AsyncSession, access: WorkspaceAccess, workflow_id: uuid.UUID, revision: int | None
) -> Workflow:
    """Locks the workflow row; with `revision`, also rejects stale client state."""
    workflow = await repository.lock_workflow(
        session, workspace_id=access.workspace_id, workflow_id=workflow_id
    )
    if workflow is None:
        raise WorkflowNotFoundError()
    if revision is not None and workflow.revision != revision:
        raise WorkflowRevisionConflictError(details={"current_revision": workflow.revision})
    return workflow


async def create_workflow(
    session: AsyncSession,
    access: WorkspaceAccess,
    request: WorkflowCreateRequest,
    *,
    idempotency: IdempotencyService,
    idempotency_key: str | None,
) -> CreatedWorkflow:
    """Creates a PENDING workflow. With an idempotency key, retries replay the first response
    and concurrent duplicates execute once (ADR-0006)."""
    claim: NewRequest | None = None
    if idempotency_key is not None:
        # The user is part of the fingerprint: another member reusing the key gets a conflict.
        payload = {"user_id": str(access.user_id), "request": request.model_dump(mode="json")}
        outcome = await idempotency.begin(
            session,
            workspace_id=access.workspace_id,
            operation=CREATE_OPERATION,
            key=idempotency_key,
            payload=payload,
        )
        if isinstance(outcome, StoredResponse):
            await session.rollback()
            return CreatedWorkflow(outcome.status_code, outcome.body, replayed=True)
        claim = outcome

    settings = request.settings
    workflow = Workflow(
        id=uuid.uuid4(),
        workspace_id=access.workspace_id,
        created_by_user_id=access.user_id,
        prompt=request.prompt,
        kind=request.kind,
        status=W.PENDING,
        autonomy_policy=settings.autonomy_policy,
        budget_limit=settings.budget_limit,
        currency=settings.currency,
        max_parallel_tasks=settings.max_parallel_tasks,
        allow_dynamic_agent_proposals=settings.allow_dynamic_agent_proposals,
        deadline=settings.deadline,
        revision=1,
    )
    session.add(workflow)
    await session.flush()
    # The prompt is deliberately not copied into the event (handoff 5.8).
    record_event(
        session,
        workflow,
        WorkflowEventType.WORKFLOW_CREATED,
        payload={"actor": Actor.USER.value, "user_id": str(access.user_id)},
    )
    await session.flush()
    body = workflow_response(workflow).model_dump(mode="json")
    if claim is not None:
        await idempotency.complete(session, claim, status_code=201, body=body)
    await session.commit()
    logger.info("workflow created", extra={"workflow_id": str(workflow.id)})
    return CreatedWorkflow(201, body, replayed=False)


async def create_change(
    session: AsyncSession,
    access: WorkspaceAccess,
    base_id: uuid.UUID,
    request: ChangeRequest,
    *,
    idempotency: IdempotencyService,
    idempotency_key: str | None,
) -> CreatedWorkflow:
    """Creates a PENDING change project for a completed software project (ADR-0059). It keeps the
    base's settings and project spec (so its stack profile), and records the commit of the base's
    latest passed integration, which its workspace starts from when it is first planned."""
    claim: NewRequest | None = None
    if idempotency_key is not None:
        payload = {
            "user_id": str(access.user_id),
            "base_workflow_id": str(base_id),
            "request": request.model_dump(mode="json"),
        }
        outcome = await idempotency.begin(
            session,
            workspace_id=access.workspace_id,
            operation=CHANGE_OPERATION,
            key=idempotency_key,
            payload=payload,
        )
        if isinstance(outcome, StoredResponse):
            await session.rollback()
            return CreatedWorkflow(outcome.status_code, outcome.body, replayed=True)
        claim = outcome

    base = await get_workflow(session, access, base_id)
    latest = (
        await session.execute(
            select(ProjectIntegration)
            .where(
                ProjectIntegration.workflow_id == base.id,
                ProjectIntegration.workspace_id == base.workspace_id,
                ProjectIntegration.purpose == GATE,
            )
            .order_by(ProjectIntegration.created_at.desc(), ProjectIntegration.id.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if (
        base.kind != WorkflowKind.SOFTWARE_PROJECT
        or base.status != W.COMPLETED
        or base.project_spec is None
        or latest is None
        or latest.status != IntegrationStatus.PASSED
    ):
        raise ChangeNotAvailableError(details={"status": base.status.value})
    workflow = Workflow(
        id=uuid.uuid4(),
        workspace_id=access.workspace_id,
        created_by_user_id=access.user_id,
        prompt=request.prompt,
        kind=WorkflowKind.SOFTWARE_PROJECT,
        status=W.PENDING,
        autonomy_policy=base.autonomy_policy,
        budget_limit=base.budget_limit,
        currency=base.currency,
        max_parallel_tasks=base.max_parallel_tasks,
        allow_dynamic_agent_proposals=base.allow_dynamic_agent_proposals,
        project_spec=dict(base.project_spec),
        base_workflow_id=base.id,
        base_head_sha=latest.head_sha,
        revision=1,
    )
    session.add(workflow)
    await session.flush()
    record_event(
        session,
        workflow,
        WorkflowEventType.WORKFLOW_CREATED,
        payload={
            "actor": Actor.USER.value,
            "user_id": str(access.user_id),
            "base_workflow_id": str(base.id),
        },
    )
    await session.flush()
    body = workflow_response(workflow).model_dump(mode="json")
    if claim is not None:
        await idempotency.complete(session, claim, status_code=201, body=body)
    await session.commit()
    logger.info(
        "change project created",
        extra={"workflow_id": str(workflow.id), "base_workflow_id": str(base.id)},
    )
    return CreatedWorkflow(201, body, replayed=False)


async def list_workflows(
    session: AsyncSession,
    access: WorkspaceAccess,
    *,
    status: WorkflowStatus | None,
    limit: int,
    offset: int,
    kind: WorkflowKind | None = None,
    base_workflow_id: uuid.UUID | None = None,
    search: str | None = None,
) -> tuple[list[Workflow], int]:
    return await repository.list_workflows(
        session,
        workspace_id=access.workspace_id,
        status=status,
        limit=limit,
        offset=offset,
        kind=kind,
        base_workflow_id=base_workflow_id,
        search=search.strip() if search else None,
    )


async def get_workflow(
    session: AsyncSession, access: WorkspaceAccess, workflow_id: uuid.UUID
) -> Workflow:
    workflow = await repository.get_workflow(
        session, workspace_id=access.workspace_id, workflow_id=workflow_id
    )
    if workflow is None:
        raise WorkflowNotFoundError()
    return workflow


async def user_transition(
    session: AsyncSession,
    access: WorkspaceAccess,
    workflow_id: uuid.UUID,
    *,
    target: WorkflowStatus,
    revision: int,
    reason: str | None,
) -> Workflow:
    workflow = await lock_for_change(session, access, workflow_id, revision)
    if (workflow.status, target) in _ADMIN_TRANSITIONS and not role_at_least(
        access.role, WorkspaceRole.ADMIN
    ):
        raise InsufficientRoleError()
    decision = _PLAN_DECISIONS.get((workflow.status, target))
    if decision is not None:
        # The same decision as on the plan's approval request (ADR-0035), so it is attributed.
        await session.run_sync(
            lambda sync: engine.close_interventions(
                sync,
                workflow,
                status=InterventionStatus.RESOLVED,
                resolution={"decision": decision},
                subject=InterventionSubject.PLAN_APPROVAL,
                resolved_by_user_id=access.user_id,
                decided_role=access.role,
            )
        )
    await transition_workflow(
        session, workflow, target, actor=Actor.USER, reason=reason, user_id=access.user_id
    )
    await session.commit()
    return workflow


async def delete_workflow(
    session: AsyncSession, access: WorkspaceAccess, workflow_id: uuid.UUID, *, revision: int
) -> None:
    """Soft-deletes an idle workflow (ADR-0058, ADMIN): it disappears from every API read, its
    history rows stay, and a worker purges its workspace and stored files."""
    workflow = await lock_for_change(session, access, workflow_id, revision)
    if workflow.status not in DELETABLE_STATUSES:
        raise WorkflowActiveError(details={"status": workflow.status.value})
    workflow.deleted_at = datetime.now(UTC)
    workflow.deleted_by_user_id = access.user_id
    workflow.revision += 1
    engine.record_event(
        session,
        workflow,
        WorkflowEventType.WORKFLOW_DELETED,
        payload={"user_id": str(access.user_id)},
    )
    outbox.enqueue(
        session,
        outbox.WORKFLOW_PURGE,
        workspace_id=workflow.workspace_id,
        workflow_id=workflow.id,
        payload={"workspace_id": str(workflow.workspace_id), "workflow_id": str(workflow.id)},
    )
    await session.commit()
    logger.info("workflow deleted", extra={"workflow_id": str(workflow.id)})


async def list_events(
    session: AsyncSession,
    access: WorkspaceAccess,
    workflow_id: uuid.UUID,
    *,
    after_sequence: int,
    limit: int,
    task_id: uuid.UUID | None = None,
    category: EventCategory | None = None,
) -> list[WorkflowEvent]:
    """Events in order; optionally one task's, or one category's (ADR-0042)."""
    workflow = await get_workflow(session, access, workflow_id)
    return await repository.list_events(
        session,
        workflow,
        after_sequence=after_sequence,
        limit=limit,
        task_id=task_id,
        event_types=event_types(category) if category is not None else None,
    )


async def retry_analysis(
    session: AsyncSession, access: WorkspaceAccess, workflow_id: uuid.UUID
) -> Workflow:
    """Requests a new prompt analysis after a failure (or for a workflow planned before
    analysis existed). Does not change the workflow's revision: the plan is untouched."""
    workflow = await lock_for_change(session, access, workflow_id, revision=None)
    if (
        workflow.status not in _ANALYSIS_RETRY_STATUSES
        or workflow.analysis_status not in _ANALYSIS_RETRYABLE
    ):
        raise AnalysisNotRetryableError(
            details={
                "status": workflow.status.value,
                "analysis_status": workflow.analysis_status.value,
            }
        )
    await request_analysis(session, workflow, actor=Actor.USER)
    await session.commit()
    return workflow


async def list_plan_drafts(
    session: AsyncSession, access: WorkspaceAccess, workflow_id: uuid.UUID
) -> list[WorkflowPlan]:
    workflow = await get_workflow(session, access, workflow_id)
    return await repository.list_plan_drafts(session, workflow)


async def regenerate_plan(
    session: AsyncSession, access: WorkspaceAccess, workflow_id: uuid.UUID
) -> Workflow:
    """Requests another plan draft (Step 2.3). Earlier drafts are kept; the plan and the
    workflow's revision are untouched until a draft is confirmed (Step 2.5)."""
    workflow = await lock_for_change(session, access, workflow_id, revision=None)
    if (
        workflow.status not in _ANALYSIS_RETRY_STATUSES
        or workflow.analysis_status != AnalysisStatus.READY
        or workflow.plan_status == PlanStatus.PENDING
    ):
        raise PlanNotRegeneratableError(
            details={"status": workflow.status.value, "plan_status": workflow.plan_status.value}
        )
    await request_plan(session, workflow, actor=Actor.USER)
    await session.commit()
    return workflow


async def request_replan(
    session: AsyncSession, access: WorkspaceAccess, workflow_id: uuid.UUID
) -> Workflow:
    """Requests a draft of the remaining work of a paused or blocked workflow (ADR-0033). The
    planning job drafts it in a worker; nothing changes until a person confirms it."""
    workflow = await lock_for_change(session, access, workflow_id, revision=None)
    if (
        workflow.status not in REPLAN_STATUSES
        or workflow.analysis_status != AnalysisStatus.READY
        or workflow.plan_status == PlanStatus.PENDING
    ):
        raise ReplanNotAllowedError(
            details={
                "status": workflow.status.value,
                "analysis_status": workflow.analysis_status.value,
                "plan_status": workflow.plan_status.value,
            }
        )
    await request_plan(session, workflow, actor=Actor.USER)
    await session.commit()
    return workflow


async def preview_plan_draft(
    session: AsyncSession, access: WorkspaceAccess, workflow_id: uuid.UUID, version: int
) -> DraftPreview:
    """A draft with its DAG validation against the workspace's current agents (Step 2.4)."""
    workflow = await get_workflow(session, access, workflow_id)
    draft = await repository.get_plan_draft(session, workflow, version)
    if draft is None:
        raise PlanDraftNotFoundError()
    proposal = PlanProposal.model_validate(draft.plan)
    skills = await agents_repository.active_capabilities(session, workspace_id=access.workspace_id)
    report = analyse_plan(
        proposal.tasks,
        max_parallel_tasks=workflow.max_parallel_tasks,
        available_skills=skills,
        completed_keys=[item["key"] for item in draft.basis or []],
    )
    return DraftPreview(draft=draft, report=report)
