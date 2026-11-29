"""Why a project needs a person, or has stalled (ADR-0081): pure rules."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest

from app.models import AnalysisStatus, PlanStatus, Workflow, WorkflowStatus
from app.services.attention import STALL_AFTER, Activity, reasons

NOW = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)
W = WorkflowStatus


def _workflow(status: WorkflowStatus, **fields: object) -> Workflow:
    values: dict[str, object] = {
        "analysis_status": AnalysisStatus.READY,
        "plan_status": PlanStatus.READY,
        "autopilot_user_id": None,
        "updated_at": NOW,
    }
    values.update(fields)
    return Workflow(id=uuid.uuid4(), status=status, **values)


@pytest.mark.parametrize(
    ("status", "fields", "expected"),
    [
        (W.PLANNING, {"analysis_status": AnalysisStatus.FAILED}, ["PLANNING_FAILED"]),
        (W.PLANNING, {"plan_status": PlanStatus.FAILED}, ["PLANNING_FAILED"]),
        (W.PLANNING, {"plan_status": PlanStatus.NOT_REQUESTED}, ["QUESTIONS"]),
        (W.PLANNING, {}, ["PLAN_READY"]),
        (W.AWAITING_APPROVAL, {}, ["APPROVAL_NEEDED"]),
        (W.READY, {}, ["READY_TO_START"]),
        (W.PAUSED, {}, ["PAUSED"]),
        (W.BLOCKED, {}, ["BLOCKED"]),
        (W.COMPLETED, {}, []),
        (W.CANCELLED, {}, []),
    ],
)
def test_status_reasons(
    status: WorkflowStatus, fields: dict[str, object], expected: list[str]
) -> None:
    assert reasons(_workflow(status, **fields), Activity(last_activity=NOW), NOW) == expected


def test_running_projects_name_tasks_without_an_agent_and_tasks_for_people() -> None:
    activity = Activity(unassigned_ready=1, tasks_need_people=2, open_requests=1, last_activity=NOW)
    assert reasons(_workflow(W.RUNNING), activity, NOW) == [
        "OPEN_REQUESTS",
        "NO_AGENT",
        "TASKS_NEED_PEOPLE",
    ]


def test_build_it_for_me_takes_the_waiting_steps_itself() -> None:
    on = {"autopilot_user_id": uuid.uuid4()}
    for status in (W.PLANNING, W.AWAITING_APPROVAL, W.READY):
        assert reasons(_workflow(status, **on), Activity(last_activity=NOW), NOW) == []
    # Failures still need a person.
    failed = _workflow(W.PLANNING, analysis_status=AnalysisStatus.FAILED, **on)
    assert reasons(failed, Activity(last_activity=NOW), NOW) == ["PLANNING_FAILED"]


def test_an_idle_running_project_stalls_after_the_threshold() -> None:
    old = NOW - STALL_AFTER - timedelta(minutes=1)
    running = _workflow(W.RUNNING)
    assert reasons(running, Activity(last_activity=old), NOW) == ["STALLED"]
    assert reasons(running, Activity(last_activity=NOW - timedelta(minutes=5)), NOW) == []
    # Anything in flight is not a stall, however old the last event.
    for busy in (
        Activity(in_flight=1, last_activity=old),
        Activity(pending_outbox=1, last_activity=old),
        Activity(running_checks=1, last_activity=old),
    ):
        assert reasons(running, busy, NOW) == []
    # Planning stalls only while a planning job is pending.
    pending = _workflow(W.PLANNING, plan_status=PlanStatus.PENDING)
    assert reasons(pending, Activity(last_activity=old), NOW) == ["STALLED"]
