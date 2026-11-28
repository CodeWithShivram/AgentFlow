"""Editing a web project's planned user flows (Step 9.25, ADR-0070)."""

import uuid
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.db.sync_session import session_scope
from app.models import Workflow, WorkflowEvent, WorkflowEventType, WorkflowStatus
from tests.integration.api_helpers import API, csrf, member, my_workspace, new_email, register

pytestmark = pytest.mark.integration

Factory = sessionmaker[Session]
FLOW = {
    "name": "Add a recipe",
    "steps": [
        {"action": "click", "target": "Add Recipe"},
        {"action": "fill", "target": "Category", "value": "Breakfast"},
        {"action": "expect_text", "target": "Saved"},
    ],
}


def _project(
    new_client: Any, admin: Factory, status: WorkflowStatus, profile: str
) -> tuple[Any, str]:
    owner = new_client()
    assert register(owner, new_email()).status_code == 201
    base = f"{API}/workspaces/{my_workspace(owner)}/workflows"
    created = owner.post(
        base,
        json={"prompt": "Build a recipe site.", "kind": "SOFTWARE_PROJECT"},
        headers=csrf(owner),
    ).json()
    with session_scope(admin) as s:
        row = s.get(Workflow, uuid.UUID(created["id"]))
        assert row is not None
        row.status = status
        row.project_spec = {"name": "recipes", "stack_profile": profile, "architecture": "a"}
        s.commit()
    return owner, f"{base}/{created['id']}"


def _patch(client: Any, url: str, flows: list[dict[str, Any]], revision: int) -> Any:
    return client.patch(
        f"{url}/ui-flows", json={"flows": flows, "revision": revision}, headers=csrf(client)
    )


def test_members_replace_the_flows_of_a_web_project_before_it_runs(
    new_client: Any, admin_factory: Factory
) -> None:
    owner, url = _project(new_client, admin_factory, WorkflowStatus.READY, "python-3.12-web")
    revision = owner.get(url).json()["revision"]

    saved = _patch(owner, url, [FLOW], revision)
    assert saved.status_code == 200, saved.text
    body = saved.json()
    assert body["revision"] == revision + 1
    assert body["project_spec"]["ui_flows"] == [
        {
            "name": "Add a recipe",
            "steps": [
                {"action": "click", "target": "Add Recipe"},
                {"action": "fill", "target": "Category", "value": "Breakfast"},
                {"action": "expect_text", "target": "Saved"},
            ],
        }
    ]
    assert body["project_spec"]["stack_profile"] == "python-3.12-web"  # the rest is kept
    with session_scope(admin_factory) as s:
        event = s.scalars(
            select(WorkflowEvent).where(
                WorkflowEvent.workflow_id == uuid.UUID(body["id"]),
                WorkflowEvent.event_type == WorkflowEventType.PROJECT_FLOWS_UPDATED,
            )
        ).one()
        assert event.payload["flows"] == 1

    stale = _patch(owner, url, [], revision)
    assert (
        stale.status_code == 409 and stale.json()["error"]["code"] == "WORKFLOW_REVISION_CONFLICT"
    )
    viewer = member(new_client, owner, "VIEWER")
    assert _patch(viewer, url, [], revision + 1).status_code == 403
    bad = {"name": "x", "steps": [{"action": "fill", "target": "Email"}]}
    assert _patch(owner, url, [bad], revision + 1).status_code == 422
    assert _patch(owner, url, [FLOW] * 4, revision + 1).status_code == 422


@pytest.mark.parametrize(
    ("status", "profile"),
    [(WorkflowStatus.RUNNING, "python-3.12-web"), (WorkflowStatus.READY, "python-3.12")],
)
def test_flows_are_refused_while_running_or_without_a_browser_check(
    new_client: Any, admin_factory: Factory, status: WorkflowStatus, profile: str
) -> None:
    owner, url = _project(new_client, admin_factory, status, profile)
    refused = _patch(owner, url, [FLOW], owner.get(url).json()["revision"])
    assert refused.status_code == 409 and refused.json()["error"]["code"] == "FLOWS_NOT_EDITABLE"
