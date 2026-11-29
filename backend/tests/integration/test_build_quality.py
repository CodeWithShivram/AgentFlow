"""Build quality through the API (ADR-0083): from stored gate runs, ignoring re-checks and
deleted projects."""

import uuid
from datetime import UTC, datetime
from typing import Any

import pytest
from sqlalchemy import update
from sqlalchemy.orm import Session, sessionmaker

from app.db.sync_session import session_scope
from app.models import IntegrationStatus, ProjectIntegration, Workflow
from tests.integration.api_helpers import API, csrf, my_workspace, new_email, register

pytestmark = pytest.mark.integration

Factory = sessionmaker[Session]


def test_the_build_panel_counts_gate_runs_per_stack(
    new_client: Any, admin_factory: Factory
) -> None:
    owner = new_client()
    assert register(owner, new_email()).status_code == 201
    workspace = my_workspace(owner)
    base = f"{API}/workspaces/{workspace}/workflows"

    def project(stack: str, runs: list[tuple[IntegrationStatus, str]]) -> str:
        body = {"prompt": "Build it.", "kind": "SOFTWARE_PROJECT"}
        workflow_id = owner.post(base, json=body, headers=csrf(owner)).json()["id"]
        with session_scope(admin_factory) as s:
            for status, purpose in runs:
                s.add(
                    ProjectIntegration(
                        id=uuid.uuid4(), workspace_id=uuid.UUID(workspace),
                        workflow_id=uuid.UUID(workflow_id), head_sha="a" * 40,
                        stack_profile=stack, status=status, checks=[], purpose=purpose,
                        finished_at=datetime.now(UTC),
                    )
                )  # fmt: skip
                s.flush()
            s.commit()
        return str(workflow_id)

    P, F = IntegrationStatus.PASSED, IntegrationStatus.FAILED
    project("node-24-react", [(P, "gate"), (F, "recheck")])  # a re-check never counts
    project("node-24-react", [(F, "gate"), (P, "gate")])
    deleted = project("python-3.12", [(F, "gate")])
    with session_scope(admin_factory) as s:
        s.execute(
            update(Workflow)
            .where(Workflow.id == uuid.UUID(deleted))
            .values(status="CANCELLED", deleted_at=datetime.now(UTC))
        )
        s.commit()

    body = owner.get(f"{API}/workspaces/{workspace}/analytics/builds?days=30").json()
    assert body["days"] == 30
    assert [s["stack_profile"] for s in body["stacks"]] == ["node-24-react"]
    react = body["stacks"][0]
    assert react["projects"] == 2
    assert react["passed_first_time"] == {"numerator": 1, "denominator": 2, "value": 0.5}
    assert react["passed_eventually"]["numerator"] == 2
    assert react["average_fix_rounds"] == 0.5
    assert owner.get(f"{API}/workspaces/{workspace}/analytics/builds?days=0").status_code == 422
