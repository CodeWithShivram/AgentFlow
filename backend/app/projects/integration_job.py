"""The integration gate of a software project (ADR-0051), run by workers.

Once every required task is COMPLETED and every completed task's accepted files are APPLIED
to the workspace, the project's stack profile checks run in the Docker sandbox (ADR-0050) on the
composed tree at the workspace's current commit. The job follows the planner's shape:

- `claim` (one transaction): consume the event, lock the workflow, check it is a RUNNING
  software project whose work is all applied and has no integration running, then record a
  RUNNING `project_integrations` row for the current commit;
- `execute` (no transaction, no database): run each check in the sandbox;
- `finish` (one transaction): store the outcome once, then, if the workflow is still RUNNING
  at that commit, complete it (PASSED) or block it with the failure code (FAILED, NOT_RUN).

A project is never COMPLETED without a PASSED integration (the engine checks it too). A sandbox
that cannot run is NOT_RUN, never passed. People can retry by resuming the blocked workflow,
or replan its work (ADR-0033).
"""

import io
import json
import logging
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.artifacts.records import store_artifact
from app.artifacts.storage import ArtifactStorageError, LocalArtifactStorage
from app.execution import outbox
from app.models import (
    AgentExecution,
    ArtifactKind,
    ExecutionStatus,
    IntegrationStatus,
    ProjectIntegration,
    TaskStatus,
    Workflow,
    WorkflowKind,
    WorkflowStatus,
    WorkflowTask,
    WorkspaceApplication,
    WorkspaceApplicationStatus,
)
from app.models.project_integration import GATE, RECHECK
from app.projects import integration_rework
from app.projects.profiles import PROFILES
from app.projects.workspace import ProjectWorkspaces, WorkspaceError
from app.sandbox.runner import DockerSandbox, SandboxUnavailableError
from app.workflows import engine
from app.workflows.state_machine import Actor

logger = logging.getLogger("agentflow.projects")

CONSUMER = "integrate_project"
# Longer than the Celery hard time limit of the job (960 s), so only lost runs are closed.
STALE_AFTER = timedelta(minutes=30)


# Where the browser check reads the planned flows (ADR-0062).
UI_FLOWS_INPUT = ".agentflow/ui-flows.json"


@dataclass(frozen=True)
class IntegrationJob:
    integration_id: uuid.UUID
    workspace_id: uuid.UUID
    workflow_id: uuid.UUID
    head_sha: str
    stack_profile: str
    project_path: Path
    # Web profiles (ADR-0062): the planned browser flows, run by the preview check.
    ui_flows: list[dict[str, Any]] = field(default_factory=list)


@dataclass(frozen=True)
class IntegrationOutcome:
    status: IntegrationStatus
    checks: list[dict[str, Any]]
    error_code: str | None
    # Web profiles (ADR-0057): the page screenshot the preview check left, if any.
    preview: bytes | None = None
    # Web profiles (ADR-0074): the screenshot at the end of each planned flow, by position.
    flow_previews: list[bytes | None] = field(default_factory=list)


def _lock(session: Session, workspace_id: uuid.UUID, workflow_id: uuid.UUID) -> Workflow | None:
    return session.execute(
        select(Workflow)
        .where(Workflow.id == workflow_id, Workflow.workspace_id == workspace_id)
        .with_for_update()
    ).scalar_one_or_none()


def all_work_applied(session: Session, workflow: Workflow) -> bool:
    """Every required task is COMPLETED and every COMPLETED task's latest successful attempt is
    APPLIED to the workspace."""
    tasks = [t for t in engine.list_tasks(session, workflow) if t.removed_at is None]
    required = [t for t in tasks if t.required]
    if not required or any(t.status != TaskStatus.COMPLETED for t in required):
        return False
    for task in (t for t in tasks if t.status == TaskStatus.COMPLETED):
        if not _applied(session, task):
            return False
    return True


def _applied(session: Session, task: WorkflowTask) -> bool:
    latest = session.execute(
        select(AgentExecution.id)
        .where(
            AgentExecution.task_id == task.id,
            AgentExecution.workflow_id == task.workflow_id,
            AgentExecution.status == ExecutionStatus.SUCCEEDED,
        )
        .order_by(AgentExecution.attempt_number.desc())
        .limit(1)
    ).scalar_one_or_none()
    if latest is None:
        return False
    status = session.execute(
        select(WorkspaceApplication.status).where(WorkspaceApplication.execution_id == latest)
    ).scalar_one_or_none()
    return status == WorkspaceApplicationStatus.APPLIED


def latest_integration(session: Session, workflow: Workflow) -> ProjectIntegration | None:
    return session.execute(
        select(ProjectIntegration)
        .where(
            ProjectIntegration.workflow_id == workflow.id,
            ProjectIntegration.workspace_id == workflow.workspace_id,
            ProjectIntegration.purpose == GATE,  # re-checks never decide (ADR-0068)
        )
        .order_by(ProjectIntegration.created_at.desc(), ProjectIntegration.id.desc())
        .limit(1)
    ).scalar_one_or_none()


def claim(
    session: Session,
    workspaces: ProjectWorkspaces,
    *,
    event_id: uuid.UUID,
    workspace_id: uuid.UUID,
    workflow_id: uuid.UUID,
) -> IntegrationJob | str:
    if not outbox.record_consumed(session, event_id=event_id, consumer=CONSUMER):
        session.rollback()
        return "duplicate"
    workflow = _lock(session, workspace_id, workflow_id)
    if (
        workflow is None
        or workflow.kind != WorkflowKind.SOFTWARE_PROJECT
        or workflow.status != WorkflowStatus.RUNNING
    ):
        session.commit()
        return "stale"
    if not all_work_applied(session, workflow):
        session.commit()  # the last apply requests integration again
        return "waiting"
    latest = latest_integration(session, workflow)
    if latest is not None and latest.status == IntegrationStatus.RUNNING:
        if latest.created_at > datetime.now(UTC) - STALE_AFTER:
            session.commit()
            return "running"
        # A worker lost mid-run: close the run as not run and start a new one.
        latest.status = IntegrationStatus.NOT_RUN
        latest.error_code = "WORKER_LOST"
        latest.finished_at = datetime.now(UTC)
    profile = (workflow.project_spec or {}).get("stack_profile")
    if profile not in PROFILES:
        session.commit()
        return "stale"
    try:
        project = workspaces.project_path(workflow.workspace_id, workflow.id)
        head = workspaces.head(project)
    except WorkspaceError:
        session.commit()
        return "waiting"
    integration = ProjectIntegration(
        id=uuid.uuid4(),
        workspace_id=workflow.workspace_id,
        workflow_id=workflow.id,
        head_sha=head,
        stack_profile=str(profile),
        status=IntegrationStatus.RUNNING,
        checks=[],
    )
    session.add(integration)
    session.commit()
    return IntegrationJob(
        integration_id=integration.id,
        workspace_id=workflow.workspace_id,
        workflow_id=workflow.id,
        head_sha=head,
        stack_profile=str(profile),
        project_path=project,
        ui_flows=list((workflow.project_spec or {}).get("ui_flows") or []),
    )


RECHECK_CONSUMER = "projects.recheck"


def claim_recheck(
    session: Session,
    workspaces: ProjectWorkspaces,
    *,
    event_id: uuid.UUID,
    workspace_id: uuid.UUID,
    workflow_id: uuid.UUID,
) -> IntegrationJob | str:
    """Starts a re-check of a completed project (ADR-0068): a RUNNING run with purpose
    `recheck` at the workspace's current commit. `finish` changes no status for it, because the
    workflow is not RUNNING, and gate readers ignore re-checks."""
    if not outbox.record_consumed(session, event_id=event_id, consumer=RECHECK_CONSUMER):
        session.rollback()
        return "duplicate"
    workflow = _lock(session, workspace_id, workflow_id)
    profile = (workflow.project_spec or {}).get("stack_profile") if workflow else None
    if (
        workflow is None
        or workflow.deleted_at is not None
        or workflow.kind != WorkflowKind.SOFTWARE_PROJECT
        or workflow.status != WorkflowStatus.COMPLETED
        or profile not in PROFILES
    ):
        session.commit()
        return "stale"
    running = session.execute(
        select(ProjectIntegration.id).where(
            ProjectIntegration.workflow_id == workflow.id,
            ProjectIntegration.workspace_id == workflow.workspace_id,
            ProjectIntegration.status == IntegrationStatus.RUNNING,
        )
    ).first()
    if running is not None:
        session.commit()
        return "running"
    try:
        project = workspaces.project_path(workflow.workspace_id, workflow.id)
        head = workspaces.head(project)
    except WorkspaceError:
        session.commit()
        return "stale"
    integration = ProjectIntegration(
        id=uuid.uuid4(),
        workspace_id=workflow.workspace_id,
        workflow_id=workflow.id,
        head_sha=head,
        stack_profile=str(profile),
        status=IntegrationStatus.RUNNING,
        checks=[],
        purpose=RECHECK,
    )
    session.add(integration)
    session.commit()
    return IntegrationJob(
        integration_id=integration.id,
        workspace_id=workflow.workspace_id,
        workflow_id=workflow.id,
        head_sha=head,
        stack_profile=str(profile),
        project_path=project,
        ui_flows=list((workflow.project_spec or {}).get("ui_flows") or []),
    )


def execute(sandbox: DockerSandbox, job: IntegrationJob) -> IntegrationOutcome:
    """Runs every check of the profile, outside any transaction. All checks run, so the
    evidence is complete; the gate passes only if each one did."""
    profile = PROFILES[job.stack_profile]
    checks: list[dict[str, Any]] = []
    preview: bytes | None = None
    flow_previews: list[bytes | None] = []
    flow_paths = [f".agentflow/flow-{n}.png" for n in range(1, len(job.ui_flows) + 1)]
    for name, command in profile.checks:
        browser = profile.preview is not None and profile.preview[0] == name
        collect = [profile.preview[1], *flow_paths] if browser and profile.preview else []
        inputs = (
            {UI_FLOWS_INPUT: json.dumps(job.ui_flows).encode()} if browser and job.ui_flows else {}
        )
        try:
            result = sandbox.run(profile.image, job.project_path, list(command), collect, inputs)
        except SandboxUnavailableError as error:
            checks.append({"name": name, "outcome": "not_run"})
            return IntegrationOutcome(IntegrationStatus.NOT_RUN, checks, error.code)
        checks.append(
            {
                "name": name,
                "outcome": "passed" if result.succeeded else "failed",
                "exit_code": result.exit_code,
                "timed_out": result.timed_out,
                "duration_ms": result.duration_ms,
                "output": result.output,
                # How many planned user flows this check ran (ADR-0062), for "Verified: ...".
                **({"ui_flows": len(job.ui_flows)} if browser and job.ui_flows else {}),
            }
        )
        if collect and collect[0] in result.files:
            preview = result.files[collect[0]]
        if browser:
            flow_previews = [result.files.get(path) for path in flow_paths]
    status = (
        IntegrationStatus.PASSED
        if all(check["outcome"] == "passed" for check in checks)
        else IntegrationStatus.FAILED
    )
    code = None if status == IntegrationStatus.PASSED else "CHECKS_FAILED"
    return IntegrationOutcome(status, checks, code, preview, flow_previews)


def finish(
    session: Session,
    workspaces: ProjectWorkspaces,
    job: IntegrationJob,
    outcome: IntegrationOutcome,
    storage: LocalArtifactStorage | None = None,
) -> str:
    workflow = _lock(session, job.workspace_id, job.workflow_id)
    integration = session.get(ProjectIntegration, job.integration_id)
    if workflow is None or integration is None or integration.status != IntegrationStatus.RUNNING:
        session.commit()
        return "stale"
    # Before any change to the run: storing the preview flushes, and a finished run needs all
    # its fields at once (ck_project_integrations_finished_unless_running).
    checks = _with_preview(session, storage, workflow, integration, outcome)
    integration.status = outcome.status
    integration.checks = checks
    integration.error_code = outcome.error_code
    integration.finished_at = datetime.now(UTC)
    session.flush()
    result_note = ""
    try:
        current = workspaces.head(job.project_path)
    except WorkspaceError:
        current = None
    if workflow.status == WorkflowStatus.RUNNING and current == job.head_sha:
        if outcome.status == IntegrationStatus.PASSED:
            engine.transition_workflow(
                session, workflow, WorkflowStatus.COMPLETED, actor=Actor.SYSTEM,
                reason="integration checks passed",
            )  # fmt: skip
            engine.request_package(session, workflow)
        elif (
            outcome.error_code == "CHECKS_FAILED"
            and integration_rework.fix_rounds(session, workflow) < integration_rework.MAX_FIX_ROUNDS
        ):
            # ADR-0056: ask the owners of the failing files for a fix; the gate runs again
            # once the fixes are accepted and applied.
            tracked = workspaces.tracked_files(job.project_path)
            integration_rework.schedule_fixes(session, workflow, integration, tracked)
            result_note = "fixes requested"
        else:
            engine.transition_workflow(
                session, workflow, WorkflowStatus.BLOCKED, actor=Actor.SYSTEM,
                reason=f"integration {outcome.error_code}",
            )  # fmt: skip
    session.commit()
    result = outcome.status.value.lower()
    logger.info(
        "project integration finished",
        extra={"workflow_id": str(job.workflow_id), "outcome": result, "note": result_note},
    )
    return "fixes_requested" if result_note else result


def _with_preview(
    session: Session,
    storage: LocalArtifactStorage | None,
    workflow: Workflow,
    integration: ProjectIntegration,
    outcome: IntegrationOutcome,
) -> list[dict[str, Any]]:
    """Stores a web project's page screenshot as a UI_PREVIEW artifact (ADR-0057) and links it
    from its check. Without storage or a screenshot, the checks are returned unchanged."""
    checks = [dict(check) for check in outcome.checks]
    profile = PROFILES[integration.stack_profile]
    if storage is None or profile.preview is None:
        return checks
    # ADR-0074: one picture per planned flow (None where the flow left none), on the same check.
    flow_ids: list[str | None] = []
    for number, image in enumerate(outcome.flow_previews, start=1):
        stored = None
        if image:
            try:
                stored = store_artifact(
                    session, storage,
                    workspace_id=workflow.workspace_id, workflow_id=workflow.id,
                    kind=ArtifactKind.UI_PREVIEW,
                    filename=f"ui-flow-{number}-{integration.head_sha[:8]}.png",
                    source=io.BytesIO(image),
                )  # fmt: skip
            except ArtifactStorageError:
                stored = None
        flow_ids.append(str(stored.id) if stored is not None else None)
    if any(flow_ids):
        for check in checks:
            if check.get("name") == profile.preview[0]:
                check["flow_preview_artifact_ids"] = flow_ids
    if not outcome.preview:
        return checks
    try:
        artifact = store_artifact(
            session,
            storage,
            workspace_id=workflow.workspace_id,
            workflow_id=workflow.id,
            kind=ArtifactKind.UI_PREVIEW,
            filename=f"ui-preview-{integration.head_sha[:8]}.png",
            source=io.BytesIO(outcome.preview),
        )
    except ArtifactStorageError:
        return checks  # the run's result stands; only the picture is missing
    for check in checks:
        if check.get("name") == profile.preview[0]:
            check["preview_artifact_id"] = str(artifact.id)
    return checks
