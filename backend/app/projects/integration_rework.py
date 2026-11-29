"""Integration rework (ADR-0056): when a software project's integration checks fail, the platform
asks the tasks that own the failing files for a fix, a bounded number of times.

Completed tasks stay completed (history). For each responsible task the platform adds a **fix
task** with the same file scope, skills, agent version and criteria, plus one criterion that the
integration checks pass. Its contract carries the failed checks' output and the current content
of its scope as delimited data (`app.projects.context.fix_context`). When the fix task is
accepted and applied, its files replace that scope in the workspace and the gate runs again.

Responsibility comes from the evidence: the owners of the tracked files the failing output names
(for a fix task's scope, the newest task owning it). With no file named, every owner is asked.
After `MAX_FIX_ROUNDS` rounds a failure blocks the project for people, as before.

Joint fixes (ADR-0081): when the responsible owners include the task owning the tests and a task
owning the code they test, one fix task owns both scopes (led by the UI owner when there is one),
so the page and its tests are fixed together instead of by two agents who cannot see each other.
"""

import uuid
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    ProjectIntegration,
    TaskStatus,
    Workflow,
    WorkflowEvent,
    WorkflowEventType,
    WorkflowTask,
)
from app.projects.profiles import PROFILES
from app.projects.scope import in_scope
from app.workflows import engine
from app.workflows.state_machine import Actor

MAX_FIX_ROUNDS = 2
FIX_CRITERION = {
    "id": "integration",
    "description": "With these files, the project's integration checks pass.",
}
_FIX_DESCRIPTION = (
    "The project's integration checks failed on the composed project. Fix the files in this "
    "task's file scope so the checks pass, keeping the original task's acceptance criteria. The "
    "contract includes the failed checks' output and the scope's current files."
)


def _last_resumed(session: Session, workflow: Workflow) -> Any:
    """When a person last resumed the project from BLOCKED, if ever."""
    return session.execute(
        select(func.max(WorkflowEvent.created_at)).where(
            WorkflowEvent.workflow_id == workflow.id,
            WorkflowEvent.workspace_id == workflow.workspace_id,
            WorkflowEvent.payload["from"].astext == "BLOCKED",
            WorkflowEvent.payload["to"].astext == "RUNNING",
            WorkflowEvent.payload["actor"].astext == Actor.USER.value,
        )
    ).scalar_one_or_none()


def fix_rounds(session: Session, workflow: Workflow) -> int:
    """How many failed integrations asked for fixes since a person last resumed the project (a
    resume after a block grants fresh rounds)."""
    since = _last_resumed(session, workflow)
    query = (
        select(func.count(func.distinct(WorkflowTask.fixes_integration_id)))
        .join(ProjectIntegration, ProjectIntegration.id == WorkflowTask.fixes_integration_id)
        .where(
            WorkflowTask.workflow_id == workflow.id,
            WorkflowTask.workspace_id == workflow.workspace_id,
        )
    )
    if since is not None:
        query = query.where(ProjectIntegration.created_at > since)
    return int(session.execute(query).scalar_one())


def _original_title(session: Session, target: WorkflowTask) -> str:
    """The planned task's title, so fixes of fixes are not named 'Fix integration: Fix ...'."""
    if target.fixes_task_id is None:
        return target.title
    original = session.get(WorkflowTask, target.fixes_task_id)
    return original.title if original is not None else target.title


def failed_output(integration: ProjectIntegration) -> str:
    return "\n".join(
        str(check.get("output") or "")
        for check in integration.checks
        if check.get("outcome") == "failed"
    )


def responsible_tasks(
    tasks: list[WorkflowTask], output: str, tracked: list[str]
) -> list[WorkflowTask]:
    """The current owners (newest completed task per scope) of the files the output names; all
    owners when it names none. Ordered as the tasks were created."""
    owners = sorted(
        (
            t
            for t in tasks
            if t.removed_at is None and t.file_scope and t.status == TaskStatus.COMPLETED
        ),
        key=lambda t: t.created_at,
    )

    def owner(path: str) -> WorkflowTask | None:
        covering = [t for t in owners if in_scope(t.file_scope, path)]
        return covering[-1] if covering else None

    named = {id(t): t for p in tracked if p in output if (t := owner(p)) is not None}
    if named:
        chosen = list(named.values())
    else:
        latest: dict[tuple[str, ...], WorkflowTask] = {}
        for task in owners:
            latest[tuple(sorted(task.file_scope))] = task
        chosen = list(latest.values())
    return sorted(chosen, key=lambda t: t.created_at)


def _is_test_owner(task: WorkflowTask, test_paths: tuple[str, ...]) -> bool:
    """A task whose whole scope lies in the profile's test folders."""
    return bool(task.file_scope) and all(
        any(in_scope([folder], path) or path == folder for folder in test_paths)
        for path in task.file_scope
    )


def fix_groups(
    targets: list[WorkflowTask],
    test_paths: tuple[str, ...],
    shared_files: tuple[str, ...] = (),
    *,
    attributed: bool = True,
) -> list[list[WorkflowTask]]:
    """The responsible tasks grouped into fix tasks (pure). When the failing output named files
    (`attributed`) of both the tests' owner and code owners, the test owners join one code owner,
    which leads the group: the one with the UI skill, else one owning no shared files (setup),
    else the first. Everything else gets a fix task of its own."""
    tests = [t for t in targets if _is_test_owner(t, test_paths)]
    code = [t for t in targets if not _is_test_owner(t, test_paths)]
    if not attributed or not tests or not code:
        return [[t] for t in targets]
    lead = next(
        (t for t in code if "ui_development" in t.required_skills),
        next((t for t in code if not set(t.file_scope) & set(shared_files)), code[0]),
    )
    return [[lead, *tests] if t is lead else [t] for t in code]


def _joint_criteria(group: list[WorkflowTask]) -> list[dict[str, Any]]:
    """The group's criteria without the fix criterion; ids of later members are prefixed when
    they collide, so each criterion keeps exactly one claim."""
    criteria: list[dict[str, Any]] = []
    seen: set[str] = {str(FIX_CRITERION["id"])}
    for index, task in enumerate(group):
        for criterion in task.acceptance_criteria:
            if criterion.get("id") == FIX_CRITERION["id"]:
                continue
            item = dict(criterion)
            if str(item.get("id")) in seen:
                item["id"] = f"t{index + 1}-{item.get('id')}"
            seen.add(str(item["id"]))
            criteria.append(item)
    return criteria


def schedule_fixes(
    session: Session,
    workflow: Workflow,
    integration: ProjectIntegration,
    tracked: list[str],
) -> list[WorkflowTask]:
    """Adds one fix task per group of responsible tasks (`fix_groups`) and lets the scheduler
    dispatch them. The caller holds the workflow lock; the workflow stays RUNNING."""
    tasks = engine.list_tasks(session, workflow)
    output = failed_output(integration)
    targets = responsible_tasks(tasks, output, tracked)
    profile = PROFILES.get(str((workflow.project_spec or {}).get("stack_profile")))
    groups = fix_groups(
        targets,
        profile.test_paths if profile else (),
        profile.shared_files if profile else (),
        attributed=any(path in output for path in tracked),
    )
    created: list[WorkflowTask] = []
    for group in groups:
        target = group[0]
        criteria = _joint_criteria(group)
        scope = list(dict.fromkeys(path for task in group for path in task.file_scope))
        title = _original_title(session, target) + (" and its tests" if len(group) > 1 else "")
        fix = WorkflowTask(
            id=uuid.uuid4(),
            workspace_id=workflow.workspace_id,
            workflow_id=workflow.id,
            title=f"Fix integration: {title}"[:300],
            description=_FIX_DESCRIPTION,
            required_skills=list(target.required_skills),
            input_references=[],
            expected_output_schema=None,
            acceptance_criteria=[*criteria, dict(FIX_CRITERION)],
            deliverables=list(target.deliverables),
            priority=target.priority,
            required=True,
            status=TaskStatus.PENDING,
            revision=1,
            file_scope=scope,
            effort_points=max(task.effort_points or 1 for task in group),
            fixes_task_id=target.fixes_task_id or target.id,
            fixes_integration_id=integration.id,
            assigned_agent_id=target.assigned_agent_id,
            assigned_agent_version_id=target.assigned_agent_version_id,
        )
        session.add(fix)
        created.append(fix)
    session.flush()
    for fix in created:
        engine.record_event(
            session,
            workflow,
            WorkflowEventType.TASK_CREATED,
            task_id=fix.id,
            payload={
                "actor": Actor.SYSTEM.value,
                "reason": "integration rework",
                "fixes_task_id": str(fix.fixes_task_id),
                "integration_id": str(integration.id),
            },
        )
    engine.reconcile_workflow(session, workflow)
    return created
