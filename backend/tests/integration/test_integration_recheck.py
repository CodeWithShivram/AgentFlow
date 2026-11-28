"""Re-running a completed project's checks (Step 9.23, ADR-0068): a re-check is recorded and
shown, but never changes the project's status, its gate result, its fix rounds or packages."""

import uuid
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.db.sync_session import session_scope
from app.execution import outbox
from app.models import IntegrationStatus, OutboxEvent, ProjectIntegration, Workflow, WorkflowStatus
from app.projects import integration_job
from app.projects.workspace import ProjectWorkspaces
from app.workflows import engine
from tests.integration.api_helpers import API, csrf, member, my_workspace, new_email, register
from tests.integration.test_project_integration import (
    _built_and_applied,
    _FakeSandbox,
    _integrate,
    _workflow,
)
from tests.integration.test_project_workspace import _events

pytestmark = pytest.mark.integration

Factory = sessionmaker[Session]


def _completed(admin: Factory, worker: Factory, workspaces: ProjectWorkspaces) -> Any:
    graph = _built_and_applied(admin, worker, workspaces)
    event = _events(admin, graph, outbox.PROJECT_INTEGRATE)[-1]
    assert _integrate(worker, workspaces, _FakeSandbox(), event) == "passed"
    assert _workflow(admin, graph.workflow_id).status == WorkflowStatus.COMPLETED
    return graph


def _recheck(
    worker: Factory, workspaces: ProjectWorkspaces, event: OutboxEvent, sandbox: Any
) -> str:
    with session_scope(worker) as s:
        job = integration_job.claim_recheck(
            s, workspaces, event_id=event.id, workspace_id=event.workspace_id,
            workflow_id=uuid.UUID(event.payload["workflow_id"]),
        )  # fmt: skip
    if isinstance(job, str):
        return job
    outcome = integration_job.execute(sandbox, job)
    with session_scope(worker) as s:
        return integration_job.finish(s, workspaces, job, outcome)


def _request(admin: Factory, workflow_id: uuid.UUID) -> OutboxEvent:
    with session_scope(admin) as s:
        workflow = s.get(Workflow, workflow_id)
        assert workflow is not None
        engine.request_recheck(s, workflow)
        s.commit()
        return s.scalars(
            select(OutboxEvent)
            .where(
                OutboxEvent.workflow_id == workflow_id,
                OutboxEvent.event_type == outbox.PROJECT_RECHECK,
            )
            .order_by(OutboxEvent.created_at.desc())
        ).first()  # type: ignore[return-value]


def test_a_failing_recheck_changes_nothing_but_is_recorded(
    admin_factory: Factory, worker_factory: Factory, tmp_path: Path
) -> None:
    workspaces = ProjectWorkspaces(tmp_path / "w")
    graph = _completed(admin_factory, worker_factory, workspaces)

    event = _request(admin_factory, graph.workflow_id)
    assert _recheck(worker_factory, workspaces, event, _FakeSandbox(succeed=False)) == "failed"
    assert _recheck(worker_factory, workspaces, event, _FakeSandbox()) == "duplicate"

    assert _workflow(admin_factory, graph.workflow_id).status == WorkflowStatus.COMPLETED
    with session_scope(admin_factory) as s:
        runs = list(
            s.scalars(
                select(ProjectIntegration)
                .where(ProjectIntegration.workflow_id == graph.workflow_id)
                .order_by(ProjectIntegration.created_at)
            )
        )
        assert [(r.purpose, r.status) for r in runs] == [
            ("gate", IntegrationStatus.PASSED),
            ("recheck", IntegrationStatus.FAILED),
        ]
        workflow = s.get(Workflow, graph.workflow_id)
        assert workflow is not None
        # The gate's latest result still decides; no fix tasks were scheduled.
        latest = integration_job.latest_integration(s, workflow)
        assert latest is not None and latest.status == IntegrationStatus.PASSED
        assert len(engine.list_tasks(s, workflow)) == 3

    # A passing re-check is recorded the same way.
    again = _request(admin_factory, graph.workflow_id)
    assert _recheck(worker_factory, workspaces, again, _FakeSandbox()) == "passed"
    assert _workflow(admin_factory, graph.workflow_id).status == WorkflowStatus.COMPLETED


def test_rechecks_need_a_completed_project_and_run_one_at_a_time(
    admin_factory: Factory, worker_factory: Factory, tmp_path: Path
) -> None:
    workspaces = ProjectWorkspaces(tmp_path / "w")
    graph = _built_and_applied(admin_factory, worker_factory, workspaces)  # RUNNING, not done
    early = _request(admin_factory, graph.workflow_id)
    assert _recheck(worker_factory, workspaces, early, _FakeSandbox()) == "stale"

    graph = _completed(admin_factory, worker_factory, ProjectWorkspaces(tmp_path / "w2"))
    workspaces = ProjectWorkspaces(tmp_path / "w2")
    first, second = _request(admin_factory, graph.workflow_id), None
    with session_scope(worker_factory) as s:
        job = integration_job.claim_recheck(
            s, workspaces, event_id=first.id, workspace_id=first.workspace_id,
            workflow_id=graph.workflow_id,
        )  # fmt: skip
    assert isinstance(job, integration_job.IntegrationJob)
    second = _request(admin_factory, graph.workflow_id)
    assert _recheck(worker_factory, workspaces, second, _FakeSandbox()) == "running"


def test_the_recheck_api_is_for_members_on_completed_projects(new_client: Any) -> None:
    owner = new_client()
    assert register(owner, new_email()).status_code == 201
    base = f"{API}/workspaces/{my_workspace(owner)}/workflows"
    project = owner.post(
        base, json={"prompt": "Build a CLI.", "kind": "SOFTWARE_PROJECT"}, headers=csrf(owner)
    ).json()
    general = owner.post(base, json={"prompt": "Write a memo."}, headers=csrf(owner)).json()

    early = owner.post(f"{base}/{project['id']}/integrations/recheck", headers=csrf(owner))
    assert early.status_code == 409
    assert early.json()["error"]["code"] == "RECHECK_NOT_AVAILABLE"
    not_project = owner.post(f"{base}/{general['id']}/integrations/recheck", headers=csrf(owner))
    assert not_project.json()["error"]["code"] == "NOT_A_SOFTWARE_PROJECT"
    viewer = member(new_client, owner, "VIEWER")
    forbidden = viewer.post(f"{base}/{project['id']}/integrations/recheck", headers=csrf(viewer))
    assert forbidden.status_code == 403
    listed = owner.get(f"{base}/{project['id']}/integrations").json()
    assert listed == []
