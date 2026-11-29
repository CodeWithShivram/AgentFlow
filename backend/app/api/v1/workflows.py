"""Workflow and task endpoints under /workspaces/{workspace_id} (ADR-0009).

Routes check the minimum role and translate HTTP; rules live in app.services.workflows,
app.services.tasks and app.services.transitions.
"""

import uuid
from dataclasses import asdict
from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Path, Query, Response, status
from fastapi.responses import JSONResponse

from app.agents.selection import RULES_VERSION
from app.api.deps import DbSession, SettingsDep, workspace_role
from app.models import (
    VerificationResult,
    WorkflowKind,
    WorkflowStatus,
    WorkflowTask,
    WorkspaceRole,
)
from app.repositories import workflows as repository
from app.schemas.costs import WorkflowCostsResponse
from app.schemas.flows import FlowsUpdateRequest
from app.schemas.report import WorkflowReport
from app.schemas.workflows import (
    AgentSelectionList,
    AgentSelectionResponse,
    AgentSuggestion,
    AgentSuggestionList,
    AssignRequest,
    ChangeRequest,
    DependencyRequest,
    EventPage,
    ExecutionList,
    ExecutionResponse,
    FailedJobList,
    FailedJobResponse,
    PlanConfirmRequest,
    PlanDraftList,
    PlanDraftPreview,
    PlanDraftSummary,
    PlanIssueResponse,
    RevisionReasonRequest,
    SelectionFactor,
    TaskCreateRequest,
    TaskResponse,
    TaskUpdateRequest,
    ToolInvocationResponse,
    VerificationList,
    VerificationResponse,
    WorkflowCreateRequest,
    WorkflowEventResponse,
    WorkflowResponse,
    WorkflowTransitionRequest,
)
from app.schemas.workspaces import Page
from app.services import attention as attention_service
from app.services import autopilot as autopilot_service
from app.services import background_jobs
from app.services import costs as cost_service
from app.services import report as report_service
from app.services import tasks as task_service
from app.services import workflows as service
from app.services.authorization import WorkspaceAccess
from app.services.idempotency import IdempotencyService
from app.workflows.event_categories import EventCategory

router = APIRouter(prefix="/workspaces/{workspace_id}/workflows", tags=["workflows"])

Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0, le=100_000)]
Viewer = Annotated[WorkspaceAccess, Depends(workspace_role(WorkspaceRole.VIEWER))]
Member = Annotated[WorkspaceAccess, Depends(workspace_role(WorkspaceRole.MEMBER))]
Admin = Annotated[WorkspaceAccess, Depends(workspace_role(WorkspaceRole.ADMIN))]
IdempotencyKeyHeader = Annotated[str | None, Header(alias="Idempotency-Key", max_length=255)]


def _task(task: WorkflowTask, depends_on: list[uuid.UUID]) -> TaskResponse:
    return TaskResponse(
        id=task.id,
        workflow_id=task.workflow_id,
        title=task.title,
        description=task.description,
        required_skills=task.required_skills,
        input_references=task.input_references,
        expected_output_schema=task.expected_output_schema,
        acceptance_criteria=task.acceptance_criteria,
        deliverables=task.deliverables,
        priority=task.priority,
        required=task.required,
        removed=task.removed_at is not None,
        status=task.status,
        depends_on=sorted(depends_on),
        assigned_agent_id=task.assigned_agent_id,
        assigned_agent_version_id=task.assigned_agent_version_id,
        attempt_count=task.attempt_count,
        revision=task.revision,
        created_at=task.created_at,
        updated_at=task.updated_at,
        started_at=task.started_at,
        completed_at=task.completed_at,
        file_scope=task.file_scope,
        effort_points=task.effort_points,
    )


async def _task_response(
    session: DbSession, access: WorkspaceAccess, workflow_id: uuid.UUID, task: WorkflowTask
) -> TaskResponse:
    workflow = await service.get_workflow(session, access, workflow_id)
    deps = await task_service.dependency_map(session, workflow)
    return _task(task, deps.get(task.id, []))


# --- workflows -------------------------------------------------------------------------------


@router.post("", status_code=status.HTTP_201_CREATED, response_model=WorkflowResponse)
async def create_workflow(
    body: WorkflowCreateRequest,
    access: Member,
    session: DbSession,
    settings: SettingsDep,
    idempotency_key: IdempotencyKeyHeader = None,
) -> JSONResponse:
    """Creates a PENDING workflow. Send `Idempotency-Key` to make retries safe."""
    idempotency = IdempotencyService(ttl=timedelta(seconds=settings.idempotency_key_ttl_seconds))
    created = await service.create_workflow(
        session, access, body, idempotency=idempotency, idempotency_key=idempotency_key
    )
    headers = {"Idempotent-Replayed": "true"} if created.replayed else None
    return JSONResponse(created.body, status_code=created.status_code, headers=headers)


@router.post(
    "/{workflow_id}/changes", status_code=status.HTTP_201_CREATED, response_model=WorkflowResponse
)
async def create_change(
    workflow_id: uuid.UUID,
    body: ChangeRequest,
    access: Member,
    session: DbSession,
    settings: SettingsDep,
    idempotency_key: IdempotencyKeyHeader = None,
) -> JSONResponse:
    """Starts a change project for a completed software project (ADR-0059): a new PENDING project
    that builds on the base's verified code. Send `Idempotency-Key` to make retries safe."""
    idempotency = IdempotencyService(ttl=timedelta(seconds=settings.idempotency_key_ttl_seconds))
    created = await service.create_change(
        session, access, workflow_id, body, idempotency=idempotency, idempotency_key=idempotency_key
    )
    headers = {"Idempotent-Replayed": "true"} if created.replayed else None
    return JSONResponse(created.body, status_code=created.status_code, headers=headers)


@router.patch("/{workflow_id}/ui-flows")
async def update_ui_flows(
    workflow_id: uuid.UUID, body: FlowsUpdateRequest, access: Member, session: DbSession
) -> WorkflowResponse:
    """Replaces a web project's planned user flows (ADR-0070): before the build runs, or while
    it is paused or blocked (resuming then re-runs the checks with them)."""
    workflow = await service.update_ui_flows(session, access, workflow_id, body)
    return service.workflow_response(workflow)


@router.post("/{workflow_id}/autopilot")
async def start_autopilot(
    workflow_id: uuid.UUID, access: Member, session: DbSession
) -> WorkflowResponse:
    """Server-side "Build it for me" (ADR-0077): the API plans, confirms, approves (admins only)
    and starts this new software project as you, even with the page closed."""
    workflow = await autopilot_service.start(session, access, workflow_id)
    return service.workflow_response(workflow)


@router.delete("/{workflow_id}/autopilot")
async def stop_autopilot(
    workflow_id: uuid.UUID, access: Member, session: DbSession
) -> WorkflowResponse:
    """Stops "Build it for me"; the project stays where it is."""
    workflow = await autopilot_service.stop(session, access, workflow_id)
    return service.workflow_response(workflow)


@router.get("")
async def list_workflows(
    access: Viewer,
    session: DbSession,
    status_filter: Annotated[WorkflowStatus | None, Query(alias="status")] = None,
    kind: WorkflowKind | None = None,
    base_workflow_id: uuid.UUID | None = None,
    q: Annotated[str | None, Query(max_length=200)] = None,
    limit: Limit = 50,
    offset: Offset = 0,
) -> Page[WorkflowResponse]:
    """Workflows of the workspace, newest first; `base_workflow_id` lists a project's changes."""
    workflows, total = await service.list_workflows(
        session,
        access,
        status=status_filter,
        limit=limit,
        offset=offset,
        kind=kind,
        base_workflow_id=base_workflow_id,
        search=q,
    )
    items = [service.workflow_response(w) for w in workflows]
    return Page(items=items, total=total, limit=limit, offset=offset)


@router.get("/attention")
async def project_attention(access: Viewer, session: DbSession) -> dict[str, list[str]]:
    """Why active software projects need a person, or have stalled (ADR-0081): fixed codes per
    project id; projects with nothing to report are left out."""
    return await attention_service.workspace_summary(session, access)


@router.get("/{workflow_id}")
async def get_workflow(
    workflow_id: uuid.UUID, access: Viewer, session: DbSession
) -> WorkflowResponse:
    return service.workflow_response(await service.get_workflow(session, access, workflow_id))


@router.post("/{workflow_id}/transitions")
async def transition_workflow(
    workflow_id: uuid.UUID, body: WorkflowTransitionRequest, access: Member, session: DbSession
) -> WorkflowResponse:
    """Requests a status change. Only transitions a user may perform are accepted; approving a
    plan and unblocking need ADMIN."""
    workflow = await service.user_transition(
        session,
        access,
        workflow_id,
        target=body.to_status,
        revision=body.revision,
        reason=body.reason,
    )
    return service.workflow_response(workflow)


@router.post("/{workflow_id}/analysis")
async def retry_analysis(
    workflow_id: uuid.UUID, access: Member, session: DbSession
) -> WorkflowResponse:
    """Requests the prompt analysis again after it failed (Step 2.2). It runs in a worker;
    poll the workflow or its events for the result."""
    return service.workflow_response(await service.retry_analysis(session, access, workflow_id))


@router.get("/{workflow_id}/plan-drafts")
async def list_plan_drafts(
    workflow_id: uuid.UUID, access: Viewer, session: DbSession
) -> PlanDraftList:
    """Generated plan drafts, newest first (Step 2.3). Summaries only."""
    drafts = await service.list_plan_drafts(session, access, workflow_id)
    return PlanDraftList(
        items=[PlanDraftSummary.model_validate(d, from_attributes=True) for d in drafts]
    )


@router.get("/{workflow_id}/plan-drafts/{version}")
async def preview_plan_draft(
    workflow_id: uuid.UUID,
    version: Annotated[int, Path(ge=1)],
    access: Viewer,
    session: DbSession,
) -> PlanDraftPreview:
    """One plan draft with its DAG validation: stages and issues (Step 2.4)."""
    preview = await service.preview_plan_draft(session, access, workflow_id, version)
    draft, report = preview.draft, preview.report
    return PlanDraftPreview(
        version=draft.version,
        task_count=draft.task_count,
        prompt_version=draft.prompt_version,
        kind=draft.kind,
        basis=draft.basis,
        created_at=draft.created_at,
        plan=draft.plan,
        stages=report.stages,
        issues=[
            PlanIssueResponse(
                code=i.code, severity=i.severity, message=i.message, task_keys=list(i.task_keys)
            )
            for i in report.issues
        ],
    )


@router.post("/{workflow_id}/plan-drafts/{version}/confirm")
async def confirm_plan_draft(
    workflow_id: uuid.UUID,
    version: Annotated[int, Path(ge=1)],
    body: PlanConfirmRequest,
    access: Member,
    session: DbSession,
) -> WorkflowResponse:
    """Turns a plan draft into the workflow's tasks and dependencies (Step 2.5). Requires the
    workflow's `revision`; drafts with errors are refused and warnings must be acknowledged."""
    workflow = await task_service.confirm_plan_draft(
        session,
        access,
        workflow_id,
        version,
        revision=body.revision,
        existing_tasks=body.existing_tasks,
        acknowledge_warnings=body.acknowledge_warnings,
    )
    return service.workflow_response(workflow)


@router.post("/{workflow_id}/plan-drafts")
async def regenerate_plan(
    workflow_id: uuid.UUID, access: Member, session: DbSession
) -> WorkflowResponse:
    """Requests a new plan draft from the current analysis. It runs in a worker."""
    return service.workflow_response(await service.regenerate_plan(session, access, workflow_id))


@router.post("/{workflow_id}/replan")
async def request_replan(
    workflow_id: uuid.UUID, access: Member, session: DbSession
) -> WorkflowResponse:
    """Requests a draft of the remaining work of a paused or blocked workflow (ADR-0033). It
    runs in a worker; confirming the draft replaces the unfinished tasks."""
    return service.workflow_response(await service.request_replan(session, access, workflow_id))


@router.post("/{workflow_id}/start")
async def start_workflow(
    workflow_id: uuid.UUID, body: RevisionReasonRequest, access: Member, session: DbSession
) -> WorkflowResponse:
    """READY -> RUNNING (handoff endpoint)."""
    workflow = await service.user_transition(
        session,
        access,
        workflow_id,
        target=WorkflowStatus.RUNNING,
        revision=body.revision,
        reason=body.reason,
    )
    return service.workflow_response(workflow)


@router.post("/{workflow_id}/cancel")
async def cancel_workflow(
    workflow_id: uuid.UUID, body: RevisionReasonRequest, access: Member, session: DbSession
) -> WorkflowResponse:
    """Cancels the workflow and every unfinished task (handoff endpoint)."""
    workflow = await service.user_transition(
        session,
        access,
        workflow_id,
        target=WorkflowStatus.CANCELLED,
        revision=body.revision,
        reason=body.reason,
    )
    return service.workflow_response(workflow)


@router.get("/{workflow_id}/events")
async def list_events(
    workflow_id: uuid.UUID,
    access: Viewer,
    session: DbSession,
    after: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    task_id: uuid.UUID | None = None,
    category: EventCategory | None = None,
) -> EventPage:
    """Append-only history in order. Continue with `after=<last_sequence>`. Optionally one
    task's events, or one category's: status, planning, verification, people, recovery."""
    events = await service.list_events(
        session,
        access,
        workflow_id,
        after_sequence=after,
        limit=limit,
        task_id=task_id,
        category=category,
    )
    items = [WorkflowEventResponse.model_validate(e, from_attributes=True) for e in events]
    return EventPage(items=items, last_sequence=items[-1].sequence if items else None)


# --- tasks -----------------------------------------------------------------------------------


@router.get("/{workflow_id}/tasks")
async def list_tasks(
    workflow_id: uuid.UUID,
    access: Viewer,
    session: DbSession,
    limit: Limit = 50,
    offset: Offset = 0,
) -> Page[TaskResponse]:
    workflow = await service.get_workflow(session, access, workflow_id)
    tasks, total, deps = await task_service.list_tasks(
        session, workflow, limit=limit, offset=offset
    )
    items = [_task(t, deps.get(t.id, [])) for t in tasks]
    return Page(items=items, total=total, limit=limit, offset=offset)


@router.post("/{workflow_id}/tasks", status_code=status.HTTP_201_CREATED)
async def create_task(
    workflow_id: uuid.UUID, body: TaskCreateRequest, access: Member, session: DbSession
) -> TaskResponse:
    _, task = await task_service.create_task(session, access, workflow_id, body)
    return await _task_response(session, access, workflow_id, task)


@router.get("/{workflow_id}/tasks/{task_id}")
async def get_task(
    workflow_id: uuid.UUID, task_id: uuid.UUID, access: Viewer, session: DbSession
) -> TaskResponse:
    workflow = await service.get_workflow(session, access, workflow_id)
    task = await task_service.get_task(session, workflow, task_id)
    return await _task_response(session, access, workflow_id, task)


@router.patch("/{workflow_id}/tasks/{task_id}")
async def update_task(
    workflow_id: uuid.UUID,
    task_id: uuid.UUID,
    body: TaskUpdateRequest,
    access: Member,
    session: DbSession,
) -> TaskResponse:
    task = await task_service.update_task(session, access, workflow_id, task_id, body)
    return await _task_response(session, access, workflow_id, task)


@router.delete("/{workflow_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_workflow(
    workflow_id: uuid.UUID,
    access: Admin,
    session: DbSession,
    revision: Annotated[int, Query(ge=1)],
) -> Response:
    """Deletes a finished, cancelled or never-started workflow (ADR-0058). Its files are purged
    by a worker; usage and audit history stay."""
    await service.delete_workflow(session, access, workflow_id, revision=revision)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/{workflow_id}/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_task(
    workflow_id: uuid.UUID,
    task_id: uuid.UUID,
    access: Member,
    session: DbSession,
    revision: Annotated[int, Query(ge=1)],
) -> Response:
    """Removes the task from the plan (kept as CANCELLED history)."""
    await task_service.remove_task(session, access, workflow_id, task_id, revision=revision)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{workflow_id}/tasks/{task_id}/dependencies", status_code=status.HTTP_201_CREATED)
async def add_dependency(
    workflow_id: uuid.UUID,
    task_id: uuid.UUID,
    body: DependencyRequest,
    access: Member,
    session: DbSession,
) -> TaskResponse:
    task = await task_service.add_dependency(
        session, access, workflow_id, task_id, body.depends_on_task_id
    )
    return await _task_response(session, access, workflow_id, task)


@router.delete(
    "/{workflow_id}/tasks/{task_id}/dependencies/{depends_on_task_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def remove_dependency(
    workflow_id: uuid.UUID,
    task_id: uuid.UUID,
    depends_on_task_id: uuid.UUID,
    access: Member,
    session: DbSession,
) -> Response:
    await task_service.remove_dependency(session, access, workflow_id, task_id, depends_on_task_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{workflow_id}/tasks/{task_id}/assign")
async def assign_agent(
    workflow_id: uuid.UUID,
    task_id: uuid.UUID,
    body: AssignRequest,
    access: Member,
    session: DbSession,
) -> TaskResponse:
    """Assigns an ACTIVE agent; the task pins that agent's current published version."""
    task = await task_service.assign_agent(
        session, access, workflow_id, task_id, agent_id=body.agent_id, revision=body.revision
    )
    return await _task_response(session, access, workflow_id, task)


@router.get("/{workflow_id}/tasks/{task_id}/agent-suggestions")
async def suggest_agents(
    workflow_id: uuid.UUID, task_id: uuid.UUID, access: Viewer, session: DbSession
) -> AgentSuggestionList:
    """Every ACTIVE agent ranked for the task by the selection rules, with the reason for each
    factor (ADR-0023). Suggestions only: members still choose and assign."""
    ranked = await task_service.suggest_agents(session, access, workflow_id, task_id)
    return AgentSuggestionList(
        rules_version=RULES_VERSION,
        items=[
            AgentSuggestion(
                agent_id=c.agent_id,
                agent_name=c.agent_name,
                agent_version_id=c.agent_version_id,
                agent_version=c.agent_version,
                eligible=c.eligible,
                score=c.score,
                rank=c.rank,
                factors=[SelectionFactor(**asdict(f)) for f in c.factors],
            )
            for c in ranked
        ],
    )


@router.get("/{workflow_id}/tasks/{task_id}/agent-selections")
async def list_agent_selections(
    workflow_id: uuid.UUID, task_id: uuid.UUID, access: Viewer, session: DbSession
) -> AgentSelectionList:
    """Why each assigned agent was chosen, newest first (ADR-0023)."""
    rows = await task_service.list_agent_selections(session, access, workflow_id, task_id)
    return AgentSelectionList(
        items=[
            AgentSelectionResponse(
                id=s.id,
                agent_id=s.agent_id,
                agent_version_id=s.agent_version_id,
                decided_by_user_id=s.decided_by_user_id,
                rules_version=s.rules_version,
                eligible=s.eligible,
                score=float(s.score),
                rank=s.rank,
                top_agent_id=s.top_agent_id,
                candidate_count=s.candidate_count,
                factors=[SelectionFactor.model_validate(f) for f in s.factors],
                created_at=s.created_at,
            )
            for s in rows
        ]
    )


@router.get("/{workflow_id}/report")
async def workflow_report(
    workflow_id: uuid.UUID, access: Viewer, session: DbSession
) -> WorkflowReport:
    """The execution report (ADR-0042), composed from stored records; `final` is false while the
    workflow is still in progress."""
    return await report_service.workflow_report(session, access, workflow_id)


@router.get("/{workflow_id}/costs")
async def workflow_costs(
    workflow_id: uuid.UUID, access: Viewer, session: DbSession
) -> WorkflowCostsResponse:
    """The workflow's model calls, tokens and costs by basis (actual, estimated and mock are
    never added together), its budget status, and whether every stored cost still matches its
    price snapshot (ADR-0040)."""
    return await cost_service.workflow_costs(session, access, workflow_id)


@router.get("/{workflow_id}/failed-jobs")
async def list_failed_jobs(
    workflow_id: uuid.UUID, access: Viewer, session: DbSession
) -> FailedJobList:
    """Background jobs of this workflow the relay gave up on, newest first (ADR-0027)."""
    events = await background_jobs.list_for_workflow(session, access, workflow_id)
    return FailedJobList(items=[background_jobs.failed_job_response(e) for e in events])


@router.post("/{workflow_id}/failed-jobs/{event_id}/retry")
async def retry_failed_job(
    workflow_id: uuid.UUID, event_id: uuid.UUID, access: Admin, session: DbSession
) -> FailedJobResponse:
    """Requeues a failed job with fresh attempts (ADMIN). Safe: consumers deduplicate."""
    event = await background_jobs.retry(session, access, workflow_id, event_id)
    return background_jobs.failed_job_response(event)


@router.get("/{workflow_id}/tasks/{task_id}/executions")
async def list_executions(
    workflow_id: uuid.UUID, task_id: uuid.UUID, access: Viewer, session: DbSession
) -> ExecutionList:
    """Every attempt of the task, oldest first, with the exact agent version it used."""
    workflow = await service.get_workflow(session, access, workflow_id)
    await task_service.get_task(session, workflow, task_id)  # 404 for unknown/foreign tasks
    rows = await repository.list_executions(session, workflow, task_id)
    invocations: dict[uuid.UUID, list[ToolInvocationResponse]] = {}
    for call in await repository.list_tool_invocations(session, workflow, task_id):
        invocations.setdefault(call.execution_id, []).append(
            ToolInvocationResponse(
                id=call.id,
                tool_name=call.tool_name,
                status=call.status,
                error_code=call.error_code,
                duration_ms=call.duration_ms,
                input_hash=call.input_hash,
                output_reference=call.output_reference,
                created_at=call.created_at,
            )
        )
    verifications: dict[uuid.UUID, list[VerificationResponse]] = {}
    for result in await repository.list_verifications(session, workflow, task_id):
        verifications.setdefault(result.execution_id, []).append(_verification(result))
    items = [
        ExecutionResponse(
            id=e.id,
            task_id=e.task_id,
            attempt_number=e.attempt_number,
            status=e.status,
            agent_id=e.agent_id,
            agent_version_id=e.agent_version_id,
            agent_version=version,
            started_at=e.started_at,
            completed_at=e.completed_at,
            error_code=e.error_code,
            error_summary=e.error_summary,
            result_summary=e.result_summary,
            submission=e.submission,
            tool_invocations=invocations.get(e.id, []),
            verifications=verifications.get(e.id, []),
            rework_instructions=list(e.rework_instructions),
        )
        for e, version in rows
    ]
    return ExecutionList(items=items)


@router.get("/{workflow_id}/tasks/{task_id}/verification")
async def list_verifications(
    workflow_id: uuid.UUID, task_id: uuid.UUID, access: Viewer, session: DbSession
) -> VerificationList:
    """Platform verification results of the task's attempts, newest first (ADR-0030)."""
    workflow = await service.get_workflow(session, access, workflow_id)
    await task_service.get_task(session, workflow, task_id)  # 404 for unknown/foreign tasks
    rows = await repository.list_verifications(session, workflow, task_id)
    return VerificationList(items=[_verification(r) for r in reversed(rows)])


def _verification(row: VerificationResult) -> VerificationResponse:
    return VerificationResponse.model_validate(row, from_attributes=True)


@router.post("/{workflow_id}/tasks/{task_id}/cancel")
async def cancel_task(
    workflow_id: uuid.UUID,
    task_id: uuid.UUID,
    body: RevisionReasonRequest,
    access: Member,
    session: DbSession,
) -> TaskResponse:
    task = await task_service.cancel_task(
        session, access, workflow_id, task_id, revision=body.revision, reason=body.reason
    )
    return await _task_response(session, access, workflow_id, task)
