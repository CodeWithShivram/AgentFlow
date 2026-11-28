"""Server-side "Build it for me" (Step 9.33, ADR-0077).

A member starts the autopilot on a new software project; the API process then takes the same
steps that person would on Plan & controls, as that person: each tick opens a session scoped to
them (row-level security), re-checks their membership and role, and calls the existing services
(transitions, plan confirmation), which take the workflow lock and revision. It never decides
what a person must: it stops for failed planning, the planner's questions and plan errors, and
only an admin's autopilot approves a plan (a member's waits until someone approves it).

Several API processes may tick at once; the services' lock and revision make that safe (a lost
race is a revision conflict, retried on the next tick).
"""

import asyncio
import logging
import uuid
from dataclasses import dataclass
from typing import Literal

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.errors import AppError
from app.db.session import set_session_user
from app.models import (
    AnalysisStatus,
    PlanStatus,
    Workflow,
    WorkflowEventType,
    WorkflowKind,
    WorkflowStatus,
    WorkspaceRole,
)
from app.services import workflows as workflow_service
from app.services.authorization import WorkspaceAccess, authorize_workspace, role_at_least
from app.services.tasks import confirm_plan_draft
from app.services.transitions import record_event
from app.workflows.engine import TransitionPreconditionError

logger = logging.getLogger("agentflow.autopilot")
W = WorkflowStatus
STARTABLE = frozenset({W.PENDING, W.PLANNING, W.AWAITING_APPROVAL, W.READY})
TICK_LIMIT = 100

# Why the autopilot stopped (shown to people; fixed codes, never model text).
DONE = "DONE"
USER = "USER"
PLANNING_FAILED = "PLANNING_FAILED"
QUESTIONS = "QUESTIONS"
PLAN_ERRORS = "PLAN_ERRORS"
STEP_FAILED = "STEP_FAILED"


class AutopilotNotAvailableError(AppError):
    status_code = 409
    code = "AUTOPILOT_NOT_AVAILABLE"
    message = "Build it for me starts a new software project that is not running yet."


@dataclass(frozen=True)
class Step:
    kind: Literal["transition", "confirm", "wait", "stop"]
    target: WorkflowStatus | None = None
    reason: str | None = None


def next_step(workflow: Workflow, role: WorkspaceRole) -> Step:
    """The next thing the autopilot does for a project in this state (pure)."""
    status = workflow.status
    if status == W.PENDING:
        return Step("transition", W.PLANNING)
    if status == W.PLANNING:
        if (
            workflow.analysis_status == AnalysisStatus.FAILED
            or workflow.plan_status == PlanStatus.FAILED
        ):
            return Step("stop", reason=PLANNING_FAILED)
        if workflow.confirmed_plan_version is not None:
            return Step("transition", W.AWAITING_APPROVAL)
        if workflow.plan_status == PlanStatus.READY:
            return Step("confirm")
        if (
            workflow.analysis_status == AnalysisStatus.READY
            and workflow.plan_status == PlanStatus.NOT_REQUESTED
        ):
            return Step("stop", reason=QUESTIONS)
        return Step("wait")
    if status == W.AWAITING_APPROVAL:
        # A member's autopilot waits for an admin to approve, then carries on.
        return (
            Step("transition", W.READY)
            if role_at_least(role, WorkspaceRole.ADMIN)
            else Step("wait")
        )
    if status == W.READY:
        return Step("transition", W.RUNNING)
    return Step("stop", reason=DONE)


async def start(session: AsyncSession, access: WorkspaceAccess, workflow_id: uuid.UUID) -> Workflow:
    workflow = await workflow_service.lock_for_change(session, access, workflow_id, None)
    if workflow.kind != WorkflowKind.SOFTWARE_PROJECT or workflow.status not in STARTABLE:
        raise AutopilotNotAvailableError(details={"status": workflow.status.value})
    workflow.autopilot_user_id = access.user_id
    workflow.autopilot_stop_reason = None
    record_event(
        session, workflow, WorkflowEventType.AUTOPILOT_STARTED,
        payload={"user_id": str(access.user_id)},
    )  # fmt: skip
    await session.commit()
    return workflow


async def stop(
    session: AsyncSession, access: WorkspaceAccess, workflow_id: uuid.UUID, reason: str = USER
) -> Workflow:
    workflow = await workflow_service.lock_for_change(session, access, workflow_id, None)
    if workflow.autopilot_user_id is not None:
        workflow.autopilot_user_id = None
        workflow.autopilot_stop_reason = reason
        record_event(
            session, workflow, WorkflowEventType.AUTOPILOT_STOPPED,
            payload={"reason": reason, "user_id": str(access.user_id)},
        )  # fmt: skip
        await session.commit()
    return workflow


async def advance(session: AsyncSession, access: WorkspaceAccess, workflow_id: uuid.UUID) -> str:
    """Takes at most one step for one project; returns what it did."""
    workflow = await workflow_service.get_workflow(session, access, workflow_id)
    step = next_step(workflow, access.role)
    try:
        if step.kind == "transition" and step.target is not None:
            await workflow_service.user_transition(
                session, access, workflow.id, target=step.target,
                revision=workflow.revision, reason=None,
            )  # fmt: skip
            return f"transition:{step.target.value}"
        if step.kind == "confirm":
            drafts = await workflow_service.list_plan_drafts(session, access, workflow.id)
            latest = max(drafts, key=lambda d: d.version)
            preview = await workflow_service.preview_plan_draft(
                session, access, workflow.id, latest.version
            )
            if preview.report.has_errors:
                await stop(session, access, workflow.id, PLAN_ERRORS)
                return "stop:PLAN_ERRORS"
            await confirm_plan_draft(
                session, access, workflow.id, latest.version, revision=workflow.revision,
                existing_tasks=None, acknowledge_warnings=True,
            )  # fmt: skip
            return "confirm"
    except workflow_service.WorkflowRevisionConflictError:
        await session.rollback()
        return "retry"  # another process moved it first; look again next tick
    except (AppError, TransitionPreconditionError) as error:
        await session.rollback()
        logger.warning(
            "autopilot step failed",
            extra={
                "workflow_id": str(workflow_id),
                "code": getattr(error, "code", type(error).__name__),
            },
        )
        await stop(session, access, workflow.id, STEP_FAILED)
        return "stop:STEP_FAILED"
    if step.kind == "stop" and step.reason is not None:
        await stop(session, access, workflow.id, step.reason)
        return f"stop:{step.reason}"
    return "wait"


async def tick(factory: async_sessionmaker[AsyncSession]) -> dict[str, str]:
    """One pass over every project with the autopilot on (as each project's person)."""
    async with factory() as session:
        rows = (
            await session.execute(
                text("SELECT workflow_id, workspace_id, user_id FROM public.autopilot_work(:n)"),
                {"n": TICK_LIMIT},
            )
        ).all()
    results: dict[str, str] = {}
    for workflow_id, workspace_id, user_id in rows:
        async with factory() as session:
            try:
                await set_session_user(session, user_id)
                access = await authorize_workspace(
                    session, user_id=user_id, workspace_id=workspace_id,
                    minimum=WorkspaceRole.MEMBER,
                )  # fmt: skip
                results[str(workflow_id)] = await advance(session, access, workflow_id)
            except AppError:
                await session.rollback()
                results[str(workflow_id)] = "skipped"
    return results


async def run_forever(factory: async_sessionmaker[AsyncSession], interval: float) -> None:
    """The API's background loop (ADR-0077); stopped by cancelling the task on shutdown."""
    while True:
        try:
            await tick(factory)
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001 (a failed tick is logged; the loop keeps serving)
            logger.exception("autopilot tick failed")
        await asyncio.sleep(interval)
