"""flows updated event

Allows the PROJECT_FLOWS_UPDATED workflow event (Step 9.25, ADR-0070): a person replaced a web
project's planned user flows.

Revision ID: 0041
Revises: 0040
Create Date: 2026-11-28 16:40:00.000000+00:00
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0041"
down_revision: str | None = "0040"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# The event types allowed since migration 0037.
EVENT_TYPES_0037 = (
    "WORKFLOW_CREATED",
    "PLAN_CREATED",
    "TASK_CREATED",
    "TASK_ASSIGNED",
    "TASK_QUEUED",
    "TASK_STARTED",
    "AGENT_SUBMITTED",
    "VERIFICATION_STARTED",
    "VERIFICATION_PASSED",
    "VERIFICATION_FAILED",
    "RETRY_REQUESTED",
    "TASK_REASSIGNED",
    "APPROVAL_REQUESTED",
    "APPROVAL_RESOLVED",
    "TASK_COMPLETED",
    "WORKFLOW_COMPLETED",
    "WORKFLOW_FAILED",
    "WORKFLOW_CANCELLED",
    "WORKFLOW_STATUS_CHANGED",
    "TASK_STATUS_CHANGED",
    "TASK_UPDATED",
    "TASK_REMOVED",
    "DEPENDENCY_ADDED",
    "DEPENDENCY_REMOVED",
    "ANALYSIS_REQUESTED",
    "REQUIREMENTS_ANALYZED",
    "ANALYSIS_FAILED",
    "PLAN_REQUESTED",
    "PLAN_GENERATED",
    "PLAN_GENERATION_FAILED",
    "PLAN_CONFIRMED",
    "BACKGROUND_JOB_RETRIED",
    "INTERVENTION_OPENED",
    "INTERVENTION_RESOLVED",
    "WORKFLOW_DELETED",
)


def _in(column: str, values: Sequence[str]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


def _event_type_check(values: Sequence[str]) -> None:
    op.drop_constraint(op.f("ck_workflow_events_event_type"), "workflow_events", type_="check")
    op.create_check_constraint(
        op.f("ck_workflow_events_event_type"), "workflow_events", _in("event_type", values)
    )


def upgrade() -> None:
    _event_type_check((*EVENT_TYPES_0037, "PROJECT_FLOWS_UPDATED"))


def downgrade() -> None:
    # workflow_events is append-only, so events of the new type are deleted, not rewritten.
    op.execute("DELETE FROM workflow_events WHERE event_type = 'PROJECT_FLOWS_UPDATED'")
    _event_type_check(EVENT_TYPES_0037)
