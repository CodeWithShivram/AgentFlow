"""Server-side "Build it for me" (Step 9.33, ADR-0077): the API takes the project from PENDING to
RUNNING as the person who started it, with their row-level security and role."""

import asyncio
import uuid
from collections.abc import Callable
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.db.session import create_engine, create_session_factory
from app.db.sync_session import session_scope
from app.execution import outbox
from app.models import OutboxEvent, WorkflowEvent, WorkflowEventType
from app.services import autopilot
from tests.conftest import LOOP_FACTORY
from tests.integration.api_helpers import API, csrf, member, my_workspace, new_email, register

pytestmark = pytest.mark.integration

Factory = sessionmaker[Session]


def _tick(settings: Settings) -> dict[str, str]:
    async def run() -> dict[str, str]:
        engine = create_engine(settings)
        try:
            return await autopilot.tick(create_session_factory(engine))
        finally:
            await engine.dispose()

    return asyncio.run(run(), loop_factory=LOOP_FACTORY)


def _events(admin: Factory, workflow_id: str, event_type: str) -> list[OutboxEvent]:
    with session_scope(admin) as s:
        return list(
            s.scalars(
                select(OutboxEvent)
                .where(
                    OutboxEvent.workflow_id == uuid.UUID(workflow_id),
                    OutboxEvent.event_type == event_type,
                )
                .order_by(OutboxEvent.created_at)
            )
        )


def _project(client: Any) -> tuple[str, dict[str, Any]]:
    base = f"{API}/workspaces/{my_workspace(client)}/workflows"
    created = client.post(
        base, json={"prompt": "Build a CLI.", "kind": "SOFTWARE_PROJECT"}, headers=csrf(client)
    )
    assert created.status_code == 201
    return base, created.json()


def test_it_takes_a_new_project_to_a_running_build_as_its_admin(
    new_client: Any,
    seeded_builtins: Settings,
    admin_factory: Factory,
    jobs: dict[str, Callable[..., str]],
) -> None:
    owner = new_client()
    assert register(owner, new_email()).status_code == 201
    base, project = _project(owner)
    url = f"{base}/{project['id']}"
    started = owner.post(f"{url}/autopilot", headers=csrf(owner))
    assert started.status_code == 200 and started.json()["autopilot_user_id"]

    assert _tick(seeded_builtins) == {project["id"]: "transition:PLANNING"}
    assert _tick(seeded_builtins) == {project["id"]: "wait"}  # analysis is running
    (analysis,) = _events(admin_factory, project["id"], outbox.WORKFLOW_ANALYZE)
    assert jobs["analysis"](analysis) == "ready"
    (plan,) = _events(admin_factory, project["id"], outbox.WORKFLOW_PLAN)
    assert jobs["plan"](plan) == "ready"

    steps = [_tick(seeded_builtins)[project["id"]] for _ in range(5)]
    assert steps == [
        "confirm",
        "transition:AWAITING_APPROVAL",
        "transition:READY",
        "transition:RUNNING",
        "stop:DONE",
    ]
    body = owner.get(url).json()
    assert body["status"] == "RUNNING"
    assert body["autopilot_user_id"] is None and body["autopilot_stop_reason"] == "DONE"
    assert _tick(seeded_builtins) == {}  # nothing left to do
    with session_scope(admin_factory) as s:
        kinds = list(
            s.scalars(
                select(WorkflowEvent.event_type).where(
                    WorkflowEvent.workflow_id == uuid.UUID(project["id"]),
                    WorkflowEvent.event_type.in_(
                        [WorkflowEventType.AUTOPILOT_STARTED, WorkflowEventType.AUTOPILOT_STOPPED]
                    ),
                )
            )
        )
        assert sorted(kinds) == [
            WorkflowEventType.AUTOPILOT_STARTED,
            WorkflowEventType.AUTOPILOT_STOPPED,
        ]


def test_a_members_autopilot_waits_for_an_admin_to_approve(
    new_client: Any,
    seeded_builtins: Settings,
    admin_factory: Factory,
    jobs: dict[str, Callable[..., str]],
) -> None:
    owner = new_client()
    assert register(owner, new_email()).status_code == 201
    writer = member(new_client, owner, "MEMBER")
    base, project = _project(writer)
    url = f"{base}/{project['id']}"
    assert writer.post(f"{url}/autopilot", headers=csrf(writer)).status_code == 200

    _tick(seeded_builtins)
    jobs["analysis"](_events(admin_factory, project["id"], outbox.WORKFLOW_ANALYZE)[0])
    jobs["plan"](_events(admin_factory, project["id"], outbox.WORKFLOW_PLAN)[0])
    for _ in range(2):
        _tick(seeded_builtins)  # confirm, then send for approval
    assert owner.get(url).json()["status"] == "AWAITING_APPROVAL"
    assert _tick(seeded_builtins) == {project["id"]: "wait"}  # not an admin: it waits

    # An admin approves on Plan & controls; the member's autopilot then starts the build.
    approve = owner.post(
        f"{url}/transitions",
        json={"to_status": "READY", "revision": owner.get(url).json()["revision"]},
        headers=csrf(owner),
    )
    assert approve.status_code == 200
    assert _tick(seeded_builtins) == {project["id"]: "transition:RUNNING"}


def test_autopilot_is_for_new_software_projects_and_members(
    new_client: Any, seeded_builtins: Settings
) -> None:
    owner = new_client()
    assert register(owner, new_email()).status_code == 201
    base, project = _project(owner)
    general = owner.post(base, json={"prompt": "Write a memo."}, headers=csrf(owner)).json()
    refused = owner.post(f"{base}/{general['id']}/autopilot", headers=csrf(owner))
    assert refused.status_code == 409
    assert refused.json()["error"]["code"] == "AUTOPILOT_NOT_AVAILABLE"
    viewer = member(new_client, owner, "VIEWER")
    assert viewer.post(f"{base}/{project['id']}/autopilot", headers=csrf(viewer)).status_code == 403

    assert owner.post(f"{base}/{project['id']}/autopilot", headers=csrf(owner)).status_code == 200
    stopped = owner.delete(f"{base}/{project['id']}/autopilot", headers=csrf(owner)).json()
    assert stopped["autopilot_user_id"] is None and stopped["autopilot_stop_reason"] == "USER"
    assert _tick(seeded_builtins) == {}
