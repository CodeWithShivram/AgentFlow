"""The server-side autopilot's step rules (ADR-0077), without a database."""

import pytest

from app.models import AnalysisStatus, PlanStatus, Workflow, WorkflowStatus, WorkspaceRole
from app.services.autopilot import Step, next_step

W, A, P = WorkflowStatus, AnalysisStatus, PlanStatus


def _workflow(
    status: WorkflowStatus,
    analysis: AnalysisStatus = A.NOT_REQUESTED,
    plan: PlanStatus = P.NOT_REQUESTED,
    confirmed: int | None = None,
) -> Workflow:
    return Workflow(
        status=status, analysis_status=analysis, plan_status=plan, confirmed_plan_version=confirmed
    )


@pytest.mark.parametrize(
    ("workflow", "role", "step"),
    [
        (_workflow(W.PENDING), WorkspaceRole.MEMBER, Step("transition", W.PLANNING)),
        (_workflow(W.PLANNING, A.PENDING), WorkspaceRole.MEMBER, Step("wait")),
        (_workflow(W.PLANNING, A.READY, P.PENDING), WorkspaceRole.MEMBER, Step("wait")),
        (_workflow(W.PLANNING, A.READY, P.READY), WorkspaceRole.MEMBER, Step("confirm")),
        (
            _workflow(W.PLANNING, A.READY, P.READY, 1),
            WorkspaceRole.MEMBER,
            Step("transition", W.AWAITING_APPROVAL),
        ),
        (
            _workflow(W.PLANNING, A.FAILED),
            WorkspaceRole.MEMBER,
            Step("stop", reason="PLANNING_FAILED"),
        ),
        (
            _workflow(W.PLANNING, A.READY, P.FAILED),
            WorkspaceRole.MEMBER,
            Step("stop", reason="PLANNING_FAILED"),
        ),
        (
            _workflow(W.PLANNING, A.READY, P.NOT_REQUESTED),
            WorkspaceRole.MEMBER,
            Step("stop", reason="QUESTIONS"),
        ),
        (_workflow(W.AWAITING_APPROVAL), WorkspaceRole.MEMBER, Step("wait")),
        (_workflow(W.AWAITING_APPROVAL), WorkspaceRole.ADMIN, Step("transition", W.READY)),
        (_workflow(W.READY), WorkspaceRole.MEMBER, Step("transition", W.RUNNING)),
        (_workflow(W.RUNNING), WorkspaceRole.MEMBER, Step("stop", reason="DONE")),
        (_workflow(W.CANCELLED), WorkspaceRole.OWNER, Step("stop", reason="DONE")),
    ],
)
def test_next_step(workflow: Workflow, role: WorkspaceRole, step: Step) -> None:
    assert next_step(workflow, role) == step
