"""Live previews (Step 9.34, ADR-0078) against real PostgreSQL: the API records requests and
writes outbox rows; the worker jobs claim, finish and expire them. Docker is faked here (the
real containers are covered by tests/integration/test_preview_sandbox.py)."""

import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import select, update
from sqlalchemy.orm import Session, sessionmaker

from app.db.sync_session import session_scope
from app.execution import outbox
from app.models import OutboxEvent, PreviewStatus, ProjectPreview, Workflow, WorkflowStatus
from app.projects import preview_job
from app.projects.workspace import ProjectWorkspaces
from app.services import previews
from tests.integration.api_helpers import API, csrf, member, my_workspace, new_email, register

pytestmark = pytest.mark.integration

Factory = sessionmaker[Session]


def _project(client: Any, admin: Factory, *, web: bool = True) -> str:
    """A software project whose build stopped (BLOCKED), on the web profile or not."""
    base = f"{API}/workspaces/{my_workspace(client)}/workflows"
    created = client.post(
        base, json={"prompt": "Build a site.", "kind": "SOFTWARE_PROJECT"}, headers=csrf(client)
    )
    assert created.status_code == 201
    workflow_id = created.json()["id"]
    profile = previews.WEB_PROFILE if web else "python-3.12"
    with session_scope(admin) as s:
        s.execute(
            update(Workflow)
            .where(Workflow.id == uuid.UUID(workflow_id))
            .values(status=WorkflowStatus.BLOCKED, project_spec={"stack_profile": profile})
        )
        s.commit()
    return f"{base}/{workflow_id}"


def _events(admin: Factory, workflow_url: str, event_type: str) -> list[OutboxEvent]:
    workflow_id = uuid.UUID(workflow_url.rsplit("/", 1)[1])
    with session_scope(admin) as s:
        return list(
            s.scalars(
                select(OutboxEvent)
                .where(OutboxEvent.workflow_id == workflow_id, OutboxEvent.event_type == event_type)
                .order_by(OutboxEvent.created_at)
            )
        )


def _claim(worker: Factory, workspaces: ProjectWorkspaces, event: OutboxEvent) -> object:
    with session_scope(worker) as s:
        return preview_job.claim_start(
            s, workspaces, event_id=event.id, workspace_id=event.workspace_id,
            workflow_id=uuid.UUID(event.payload["workflow_id"]),
            preview_id=uuid.UUID(event.payload["preview_id"]),
        )  # fmt: skip


def test_a_member_starts_views_and_stops_a_preview(
    new_client: Any, admin_factory: Factory, worker_factory: Factory, tmp_path: Path
) -> None:
    owner = new_client()
    assert register(owner, new_email()).status_code == 201
    url = _project(owner, admin_factory)
    assert owner.get(f"{url}/preview").json() is None

    started = owner.post(f"{url}/preview", headers=csrf(owner))
    assert started.status_code == 202
    body = started.json()
    assert body["status"] == "STARTING" and body["url"] is None
    again = owner.post(f"{url}/preview", headers=csrf(owner)).json()
    assert again["id"] == body["id"]  # one active preview per project
    (event,) = _events(admin_factory, url, outbox.PROJECT_PREVIEW_START)
    assert event.payload["preview_id"] == body["id"]

    workspaces = ProjectWorkspaces(tmp_path / "w")
    project = workspaces.project_path(event.workspace_id, uuid.UUID(event.payload["workflow_id"]))
    project.mkdir(parents=True)
    job = _claim(worker_factory, workspaces, event)
    assert isinstance(job, preview_job.PreviewJob) and job.project_path == project
    assert _claim(worker_factory, workspaces, event) == "duplicate"
    with session_scope(worker_factory) as s:
        assert preview_job.finish_start(s, job.preview_id, port=49200, error_code=None) == "running"

    running = owner.get(f"{url}/preview").json()
    assert running["status"] == "RUNNING" and running["url"] == "http://127.0.0.1:49200/"

    stopped = owner.delete(f"{url}/preview", headers=csrf(owner)).json()
    assert stopped["status"] == "STOPPED" and stopped["url"] is None
    (stop_event,) = _events(admin_factory, url, outbox.PROJECT_PREVIEW_STOP)
    with session_scope(worker_factory) as s:
        assert preview_job.claim_stop(s, event_id=stop_event.id) is True
    with session_scope(worker_factory) as s:
        assert preview_job.claim_stop(s, event_id=stop_event.id) is False


def test_previews_are_for_members_on_stopped_web_projects(
    new_client: Any, admin_factory: Factory
) -> None:
    owner = new_client()
    assert register(owner, new_email()).status_code == 201
    other = _project(owner, admin_factory, web=False)
    refused = owner.post(f"{other}/preview", headers=csrf(owner))
    assert refused.status_code == 409
    assert refused.json()["error"]["code"] == "PREVIEW_NOT_AVAILABLE"

    url = _project(owner, admin_factory)
    viewer = member(new_client, owner, "VIEWER")
    assert viewer.post(f"{url}/preview", headers=csrf(viewer)).status_code == 403
    assert viewer.get(f"{url}/preview").status_code == 200

    for _ in range(previews.MAX_ACTIVE_PER_WORKSPACE):
        extra = _project(owner, admin_factory)
        assert owner.post(f"{extra}/preview", headers=csrf(owner)).status_code == 202
    limited = owner.post(f"{url}/preview", headers=csrf(owner))
    assert limited.status_code == 409
    assert limited.json()["error"]["code"] == "PREVIEW_LIMIT_REACHED"


def test_a_preview_stopped_while_starting_is_torn_down_and_old_ones_expire(
    new_client: Any, admin_factory: Factory, worker_factory: Factory, tmp_path: Path
) -> None:
    owner = new_client()
    assert register(owner, new_email()).status_code == 201
    url = _project(owner, admin_factory)
    owner.post(f"{url}/preview", headers=csrf(owner))
    (event,) = _events(admin_factory, url, outbox.PROJECT_PREVIEW_START)
    workspaces = ProjectWorkspaces(tmp_path / "w")
    workspaces.project_path(event.workspace_id, uuid.UUID(event.payload["workflow_id"])).mkdir(
        parents=True
    )
    job = _claim(worker_factory, workspaces, event)
    assert isinstance(job, preview_job.PreviewJob)
    owner.delete(f"{url}/preview", headers=csrf(owner))  # stopped mid-start
    with session_scope(worker_factory) as s:
        # The start job learns it was stopped, so it removes what it started.
        assert preview_job.finish_start(s, job.preview_id, port=49201, error_code=None) == "stopped"

    second = uuid.UUID(owner.post(f"{url}/preview", headers=csrf(owner)).json()["id"])
    with session_scope(worker_factory) as s:
        assert second not in preview_job.stop_expired(s)  # not expired yet
    later = datetime.now(UTC) + previews.PREVIEW_TTL + timedelta(minutes=1)
    with session_scope(worker_factory) as s:
        assert second in preview_job.stop_expired(s, now=later)
    with session_scope(admin_factory) as s:
        row = s.get(ProjectPreview, second)
        assert row is not None and row.status == PreviewStatus.STOPPED and row.stopped_at


def test_a_missing_workspace_fails_the_preview_with_a_code(
    new_client: Any, admin_factory: Factory, worker_factory: Factory, tmp_path: Path
) -> None:
    owner = new_client()
    assert register(owner, new_email()).status_code == 201
    url = _project(owner, admin_factory)
    owner.post(f"{url}/preview", headers=csrf(owner))
    (event,) = _events(admin_factory, url, outbox.PROJECT_PREVIEW_START)
    assert _claim(worker_factory, ProjectWorkspaces(tmp_path / "none"), event) == "failed"
    body = owner.get(f"{url}/preview").json()
    assert body["status"] == "FAILED" and body["error_code"] == "WORKSPACE_MISSING"
