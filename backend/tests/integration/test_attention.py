"""Project attention (ADR-0081) through the API: the workspace summary and the progress field."""

import uuid
from typing import Any

import pytest
from sqlalchemy import update
from sqlalchemy.orm import Session, sessionmaker

from app.db.sync_session import session_scope
from app.models import AnalysisStatus, Workflow, WorkflowStatus
from tests.integration.api_helpers import API, csrf, my_workspace, new_email, register

pytestmark = pytest.mark.integration

Factory = sessionmaker[Session]


def test_projects_that_need_a_person_say_why(new_client: Any, admin_factory: Factory) -> None:
    owner = new_client()
    assert register(owner, new_email()).status_code == 201
    base = f"{API}/workspaces/{my_workspace(owner)}/workflows"

    def create() -> str:
        body = {"prompt": "Build a CLI.", "kind": "SOFTWARE_PROJECT"}
        created = owner.post(base, json=body, headers=csrf(owner))
        assert created.status_code == 201
        return str(created.json()["id"])

    failed, fresh = create(), create()
    with session_scope(admin_factory) as s:
        s.execute(
            update(Workflow)
            .where(Workflow.id == uuid.UUID(failed))
            .values(status=WorkflowStatus.PLANNING, analysis_status=AnalysisStatus.FAILED)
        )
        s.commit()

    summary = owner.get(f"{base}/attention")
    assert summary.status_code == 200
    assert summary.json() == {failed: ["PLANNING_FAILED"]}  # the new PENDING one needs nothing
    progress = owner.get(f"{base}/{failed}/progress").json()
    assert progress["attention"] == ["PLANNING_FAILED"]
    assert owner.get(f"{base}/{fresh}/progress").json()["attention"] == []
