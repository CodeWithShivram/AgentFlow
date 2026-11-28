"""autopilot

Server-side "Build it for me" (Step 9.33, ADR-0077): `workflows.autopilot_user_id` (the person
it acts as) and `autopilot_stop_reason`, the AUTOPILOT_STARTED and AUTOPILOT_STOPPED events, and
`public.autopilot_work(limit)`: the projects with the autopilot on whose person is still a member
of the workspace. SECURITY DEFINER, executable only by the API's tenant group, because the
API's background loop has no user yet when it looks for work; it then acts as each person.

Revision ID: 0042
Revises: 0041
Create Date: 2026-11-28 19:30:00.000000+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0042"
down_revision: str | None = "0041"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

EVENT_TYPES_0041 = (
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
    "PROJECT_FLOWS_UPDATED",
)
NEW_EVENT_TYPES = ("AUTOPILOT_STARTED", "AUTOPILOT_STOPPED")
TENANT_GROUP = "agentflow_rls_tenant"


def _in(column: str, values: Sequence[str]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


def _event_type_check(values: Sequence[str]) -> None:
    op.drop_constraint(op.f("ck_workflow_events_event_type"), "workflow_events", type_="check")
    op.create_check_constraint(
        op.f("ck_workflow_events_event_type"), "workflow_events", _in("event_type", values)
    )


def upgrade() -> None:
    op.add_column("workflows", sa.Column("autopilot_user_id", sa.Uuid(), nullable=True))
    op.add_column(
        "workflows", sa.Column("autopilot_stop_reason", sa.String(length=32), nullable=True)
    )
    op.create_foreign_key(
        op.f("fk_workflows_autopilot_user_id_users"),
        "workflows",
        "users",
        ["autopilot_user_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    _event_type_check((*EVENT_TYPES_0041, *NEW_EVENT_TYPES))
    op.execute(
        """
        CREATE FUNCTION public.autopilot_work(max_rows integer)
            RETURNS TABLE (workflow_id uuid, workspace_id uuid, user_id uuid)
            LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, public AS $$
            SELECT w.id, w.workspace_id, w.autopilot_user_id
            FROM public.workflows w
            JOIN public.workspace_members m
              ON m.workspace_id = w.workspace_id AND m.user_id = w.autopilot_user_id
            WHERE w.autopilot_user_id IS NOT NULL AND w.deleted_at IS NULL
            ORDER BY w.updated_at
            LIMIT max_rows
        $$
        """
    )
    op.execute("REVOKE ALL ON FUNCTION public.autopilot_work(integer) FROM PUBLIC")
    op.execute(f"GRANT EXECUTE ON FUNCTION public.autopilot_work(integer) TO {TENANT_GROUP}")


def downgrade() -> None:
    op.execute("DROP FUNCTION public.autopilot_work(integer)")
    op.execute(
        "DELETE FROM workflow_events WHERE event_type IN ('AUTOPILOT_STARTED', 'AUTOPILOT_STOPPED')"
    )
    _event_type_check(EVENT_TYPES_0041)
    op.drop_constraint(
        op.f("fk_workflows_autopilot_user_id_users"), "workflows", type_="foreignkey"
    )
    op.drop_column("workflows", "autopilot_stop_reason")
    op.drop_column("workflows", "autopilot_user_id")
