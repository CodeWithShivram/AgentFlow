"""Workflow, task, dependency and event queries. Every query is scoped by workspace_id (and,
for tasks, by workflow_id), so an ID from another workspace or workflow never matches."""

import uuid
from typing import Any

from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    AgentExecution,
    AgentSelection,
    AgentVersion,
    TaskDependency,
    TaskStatus,
    ToolInvocation,
    VerificationResult,
    Workflow,
    WorkflowEvent,
    WorkflowEventType,
    WorkflowKind,
    WorkflowPlan,
    WorkflowStatus,
    WorkflowTask,
)


async def list_workflows(
    session: AsyncSession,
    *,
    workspace_id: uuid.UUID,
    status: WorkflowStatus | None,
    limit: int,
    offset: int,
    kind: WorkflowKind | None = None,
    base_workflow_id: uuid.UUID | None = None,
    search: str | None = None,
) -> tuple[list[Workflow], int]:
    filters: list[Any] = [Workflow.workspace_id == workspace_id, Workflow.deleted_at.is_(None)]
    if status is not None:
        filters.append(Workflow.status == status)
    if kind is not None:
        filters.append(Workflow.kind == kind)
    if base_workflow_id is not None:  # the change projects of one project (ADR-0059)
        filters.append(Workflow.base_workflow_id == base_workflow_id)
    if search:  # words in the prompt or the project name, literally (ADR-0073)
        escaped = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pattern = f"%{escaped}%"
        filters.append(
            or_(
                Workflow.prompt.ilike(pattern, escape="\\"),
                Workflow.project_spec["name"].astext.ilike(pattern, escape="\\"),
            )
        )
    rows = await session.execute(
        select(Workflow)
        .where(*filters)
        .order_by(Workflow.created_at.desc(), Workflow.id)
        .limit(limit)
        .offset(offset)
    )
    total = await session.execute(select(func.count()).select_from(Workflow).where(*filters))
    return list(rows.scalars()), total.scalar_one()


async def get_workflow(
    session: AsyncSession, *, workspace_id: uuid.UUID, workflow_id: uuid.UUID
) -> Workflow | None:
    statement = select(Workflow).where(
        Workflow.id == workflow_id,
        Workflow.workspace_id == workspace_id,
        Workflow.deleted_at.is_(None),  # deleted workflows are gone for the API (ADR-0058)
    )
    return (await session.execute(statement)).scalar_one_or_none()


async def lock_workflow(
    session: AsyncSession, *, workspace_id: uuid.UUID, workflow_id: uuid.UUID
) -> Workflow | None:
    """Row lock serializing every change to a workflow, its tasks and its DAG."""
    statement = (
        select(Workflow)
        .where(
            Workflow.id == workflow_id,
            Workflow.workspace_id == workspace_id,
            Workflow.deleted_at.is_(None),
        )
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    return (await session.execute(statement)).scalar_one_or_none()


async def list_tasks(session: AsyncSession, workflow: Workflow) -> list[WorkflowTask]:
    statement = (
        select(WorkflowTask)
        .where(
            WorkflowTask.workflow_id == workflow.id,
            WorkflowTask.workspace_id == workflow.workspace_id,
        )
        .order_by(WorkflowTask.created_at, WorkflowTask.id)
    )
    # No populate_existing: it would overwrite unflushed changes on already-loaded tasks.
    return list((await session.execute(statement)).scalars())


async def page_tasks(
    session: AsyncSession, workflow: Workflow, *, limit: int, offset: int
) -> tuple[list[WorkflowTask], int]:
    scope = (
        WorkflowTask.workflow_id == workflow.id,
        WorkflowTask.workspace_id == workflow.workspace_id,
    )
    rows = await session.execute(
        select(WorkflowTask)
        .where(*scope)
        .order_by(WorkflowTask.created_at, WorkflowTask.id)
        .limit(limit)
        .offset(offset)
    )
    total = await session.execute(select(func.count()).select_from(WorkflowTask).where(*scope))
    return list(rows.scalars()), total.scalar_one()


async def get_task(
    session: AsyncSession, workflow: Workflow, task_id: uuid.UUID
) -> WorkflowTask | None:
    statement = select(WorkflowTask).where(
        WorkflowTask.id == task_id,
        WorkflowTask.workflow_id == workflow.id,
        WorkflowTask.workspace_id == workflow.workspace_id,
    )
    return (await session.execute(statement)).scalar_one_or_none()


async def count_tasks(session: AsyncSession, workflow_id: uuid.UUID) -> int:
    statement = select(func.count()).where(WorkflowTask.workflow_id == workflow_id)
    return int((await session.execute(statement)).scalar_one())


async def list_dependencies(
    session: AsyncSession, workflow_id: uuid.UUID
) -> list[tuple[uuid.UUID, uuid.UUID]]:
    """(task_id, depends_on_task_id) edges of one workflow."""
    rows = await session.execute(
        select(TaskDependency.task_id, TaskDependency.depends_on_task_id).where(
            TaskDependency.workflow_id == workflow_id
        )
    )
    return [(row[0], row[1]) for row in rows]


async def delete_dependency(
    session: AsyncSession, *, workflow_id: uuid.UUID, task_id: uuid.UUID, depends_on: uuid.UUID
) -> bool:
    result = await session.execute(
        delete(TaskDependency)
        .where(
            TaskDependency.workflow_id == workflow_id,
            TaskDependency.task_id == task_id,
            TaskDependency.depends_on_task_id == depends_on,
        )
        .returning(TaskDependency.task_id)
    )
    return result.first() is not None


async def delete_edges_touching(
    session: AsyncSession, *, workflow_id: uuid.UUID, task_id: uuid.UUID
) -> int:
    result = await session.execute(
        delete(TaskDependency)
        .where(
            TaskDependency.workflow_id == workflow_id,
            (TaskDependency.task_id == task_id) | (TaskDependency.depends_on_task_id == task_id),
        )
        .returning(TaskDependency.task_id)
    )
    return len(result.all())


async def list_events(
    session: AsyncSession,
    workflow: Workflow,
    *,
    after_sequence: int,
    limit: int,
    task_id: uuid.UUID | None = None,
    event_types: list[WorkflowEventType] | None = None,
) -> list[WorkflowEvent]:
    statement = (
        select(WorkflowEvent)
        .where(
            WorkflowEvent.workflow_id == workflow.id,
            WorkflowEvent.workspace_id == workflow.workspace_id,
            WorkflowEvent.sequence > after_sequence,
        )
        .order_by(WorkflowEvent.sequence)
        .limit(limit)
    )
    if task_id is not None:
        statement = statement.where(WorkflowEvent.task_id == task_id)
    if event_types is not None:
        statement = statement.where(WorkflowEvent.event_type.in_(event_types))
    return list((await session.execute(statement)).scalars())


async def list_executions(
    session: AsyncSession, workflow: Workflow, task_id: uuid.UUID
) -> list[tuple[AgentExecution, int]]:
    """Attempts of one task, oldest first, with the agent version number each one used."""
    rows = await session.execute(
        select(AgentExecution, AgentVersion.version)
        .join(AgentVersion, AgentVersion.id == AgentExecution.agent_version_id)
        .where(
            AgentExecution.task_id == task_id,
            AgentExecution.workflow_id == workflow.id,
            AgentExecution.workspace_id == workflow.workspace_id,
        )
        .order_by(AgentExecution.attempt_number)
    )
    return [(row[0], row[1]) for row in rows]


async def list_verifications(
    session: AsyncSession, workflow: Workflow, task_id: uuid.UUID
) -> list[VerificationResult]:
    """Verification results of every attempt of one task, oldest first (ADR-0030)."""
    rows = await session.execute(
        select(VerificationResult)
        .where(
            VerificationResult.task_id == task_id,
            VerificationResult.workflow_id == workflow.id,
            VerificationResult.workspace_id == workflow.workspace_id,
        )
        .order_by(VerificationResult.created_at, VerificationResult.id)
    )
    return list(rows.scalars())


async def max_attempt_number(session: AsyncSession, workflow: Workflow, task_id: uuid.UUID) -> int:
    """The highest attempt number of a task's executions (0 when it has none)."""
    value = await session.execute(
        select(func.max(AgentExecution.attempt_number)).where(
            AgentExecution.task_id == task_id,
            AgentExecution.workflow_id == workflow.id,
            AgentExecution.workspace_id == workflow.workspace_id,
        )
    )
    return int(value.scalar_one() or 0)


async def list_tool_invocations(
    session: AsyncSession, workflow: Workflow, task_id: uuid.UUID
) -> list[ToolInvocation]:
    """Tool calls of every attempt of one task, oldest first."""
    rows = await session.execute(
        select(ToolInvocation)
        .where(
            ToolInvocation.task_id == task_id,
            ToolInvocation.workflow_id == workflow.id,
            ToolInvocation.workspace_id == workflow.workspace_id,
        )
        .order_by(ToolInvocation.created_at, ToolInvocation.id)
    )
    return list(rows.scalars())


async def list_plan_drafts(session: AsyncSession, workflow: Workflow) -> list[WorkflowPlan]:
    """Plan drafts of the workflow, newest first."""
    rows = await session.execute(
        select(WorkflowPlan)
        .where(
            WorkflowPlan.workflow_id == workflow.id,
            WorkflowPlan.workspace_id == workflow.workspace_id,
        )
        .order_by(WorkflowPlan.version.desc())
    )
    return list(rows.scalars())


async def get_plan_draft(
    session: AsyncSession, workflow: Workflow, version: int
) -> WorkflowPlan | None:
    result = await session.execute(
        select(WorkflowPlan).where(
            WorkflowPlan.workflow_id == workflow.id,
            WorkflowPlan.workspace_id == workflow.workspace_id,
            WorkflowPlan.version == version,
        )
    )
    return result.scalar_one_or_none()


async def in_flight_by_agent(
    session: AsyncSession, *, workspace_id: uuid.UUID
) -> dict[uuid.UUID, int]:
    """Per agent, the workspace's tasks that are ASSIGNED, QUEUED or IN_PROGRESS (ADR-0023)."""
    rows = await session.execute(
        select(WorkflowTask.assigned_agent_id, func.count())
        .where(
            WorkflowTask.workspace_id == workspace_id,
            WorkflowTask.assigned_agent_id.is_not(None),
            WorkflowTask.removed_at.is_(None),
            WorkflowTask.status.in_(
                [TaskStatus.ASSIGNED, TaskStatus.QUEUED, TaskStatus.IN_PROGRESS]
            ),
        )
        .group_by(WorkflowTask.assigned_agent_id)
    )
    return {agent_id: count for agent_id, count in rows if agent_id is not None}


async def list_agent_selections(
    session: AsyncSession, workflow: Workflow, task_id: uuid.UUID
) -> list[AgentSelection]:
    """Selection rationales of one task, newest first."""
    rows = await session.execute(
        select(AgentSelection)
        .where(
            AgentSelection.task_id == task_id,
            AgentSelection.workflow_id == workflow.id,
            AgentSelection.workspace_id == workflow.workspace_id,
        )
        .order_by(AgentSelection.created_at.desc(), AgentSelection.id)
    )
    return list(rows.scalars())
