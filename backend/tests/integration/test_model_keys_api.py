"""Workspace model keys through the API and the worker (ADR-0082) against real PostgreSQL."""

import uuid
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.db.sync_session import session_scope
from app.execution import outbox
from app.llm import key_store, keys
from app.llm.gateway import ModelGateway
from app.llm.mock import MockModelAdapter
from app.llm.types import KeyFailureError
from app.models import LlmUsage, ModelCredential, OutboxEvent
from app.services.usage import record_model_call
from tests.conftest import TEST_MODEL_KEYS_MASTER, make_settings
from tests.integration.api_helpers import API, csrf, member, my_workspace, new_email, register

pytestmark = pytest.mark.integration

Factory = sessionmaker[Session]
SECRET = "sk-ant-test-key-ABCD1234"


def _base(client: Any) -> str:
    return f"{API}/workspaces/{my_workspace(client)}/model-keys"


def _add(client: Any, label: str, provider: str = "anthropic", key: str = SECRET) -> dict[str, Any]:
    created = client.post(
        _base(client),
        json={"provider": provider, "label": label, "model": f"{provider}/m-1", "key": key},
        headers=csrf(client),
    )
    assert created.status_code == 201, created.text
    return dict(created.json())


def test_admins_add_order_replace_and_delete_keys_that_are_never_shown(
    new_client: Any, admin_factory: Factory
) -> None:
    owner = new_client()
    assert register(owner, new_email()).status_code == 201
    first, second = _add(owner, "Anthropic A"), _add(owner, "OpenAI", "openai", "sk-oa-9876WXYZ")
    assert first["key_hint"] == "…1234" and SECRET not in str(first)
    assert [first["position"], second["position"]] == [0, 1]

    listing = owner.get(_base(owner)).json()
    assert listing["storage_available"] is True
    assert {p["id"] for p in listing["providers"]} == {"gemini", "anthropic", "openai"}
    assert SECRET not in str(listing)
    with session_scope(admin_factory) as s:
        row = s.get(ModelCredential, uuid.UUID(first["id"]))
        assert row is not None and row.encrypted_key and SECRET not in row.encrypted_key

    order = owner.post(
        f"{_base(owner)}/order", json={"ids": [second["id"], first["id"]]}, headers=csrf(owner)
    )
    assert [k["label"] for k in order.json()] == ["OpenAI", "Anthropic A"]
    partial = owner.post(f"{_base(owner)}/order", json={"ids": [first["id"]]}, headers=csrf(owner))
    assert partial.json()["error"]["code"] == "MODEL_KEY_ORDER_INVALID"

    replaced = owner.patch(
        f"{_base(owner)}/{first['id']}",
        json={"key": "sk-ant-new-key-5555", "enabled": False},
        headers=csrf(owner),
    ).json()
    assert replaced["key_hint"] == "…5555" and replaced["enabled"] is False
    bad_model = owner.patch(
        f"{_base(owner)}/{first['id']}", json={"model": "openai/gpt"}, headers=csrf(owner)
    )
    assert bad_model.status_code == 422

    assert owner.delete(f"{_base(owner)}/{first['id']}", headers=csrf(owner)).status_code == 204
    assert [k["label"] for k in owner.get(_base(owner)).json()["keys"]] == ["OpenAI"]
    with session_scope(admin_factory) as s:
        row = s.get(ModelCredential, uuid.UUID(first["id"]))
        assert row is not None and row.encrypted_key is None and row.deleted_at is not None


def test_only_admins_manage_keys_and_bad_input_is_refused(new_client: Any) -> None:
    owner = new_client()
    assert register(owner, new_email()).status_code == 201
    writer = member(new_client, owner, "MEMBER")
    assert writer.get(_base(owner)).status_code == 403
    for body in (
        {"provider": "mistral", "label": "x", "model": "mistral/m", "key": "k" * 12},
        {"provider": "gemini", "label": "x", "model": "openai/gpt", "key": "k" * 12},
        {"provider": "gemini", "label": "x", "model": "gemini/g", "key": "has space in it"},
    ):
        assert owner.post(_base(owner), json=body, headers=csrf(owner)).status_code == 422


def test_a_key_test_runs_in_the_worker_and_calls_record_the_key(
    new_client: Any,
    admin_factory: Factory,
    worker_factory: Factory,
    seeded_builtins: Settings,
) -> None:
    owner = new_client()
    assert register(owner, new_email()).status_code == 201
    first, second = _add(owner, "A"), _add(owner, "B", key="sk-ant-second-0002")
    queued = owner.post(f"{_base(owner)}/{first['id']}/test", headers=csrf(owner)).json()
    assert queued["test_status"] == "PENDING"
    with session_scope(admin_factory) as s:
        (event,) = s.scalars(
            select(OutboxEvent).where(
                OutboxEvent.event_type == outbox.MODEL_KEY_TEST,
                OutboxEvent.payload["credential_id"].astext == first["id"],
            )
        ).all()

    adapter = MockModelAdapter()
    store = key_store.DatabaseKeyStore(worker_factory, TEST_MODEL_KEYS_MASTER)
    gateway = ModelGateway(
        make_settings(),
        adapter,
        lambda record: record_model_call(worker_factory, record),
        sleep=lambda _s: None,
        key_store=store,
    )
    workspace_id = uuid.UUID(event.payload["workspace_id"])
    run = key_store.run_key_test(
        worker_factory, gateway, TEST_MODEL_KEYS_MASTER,
        event_id=event.id, workspace_id=workspace_id, credential_id=uuid.UUID(first["id"]),
    )  # fmt: skip
    assert run == "ok" and adapter.calls == [("anthropic/m-1", SECRET)]
    tested = owner.get(_base(owner)).json()["keys"][0]
    assert tested["test_status"] == "OK" and tested["tested_at"]

    # A call through the store: the first key is out of credit, so it rests and B serves.
    from app.llm.types import CallContext, ChatMessage, ModelRequest

    adapter.script("key_api", KeyFailureError(keys.KEY_QUOTA_EXHAUSTED), "fine")
    request = ModelRequest(purpose="key_api", messages=[ChatMessage(role="user", content="hi")])
    assert gateway.complete(CallContext(workspace_id=workspace_id), request).text == "fine"
    keys_now = owner.get(_base(owner)).json()["keys"]
    assert keys_now[0]["resting_until"] and keys_now[0]["last_error_code"] == "KEY_QUOTA_EXHAUSTED"
    assert keys_now[1]["last_used_at"] and keys_now[1]["resting_until"] is None
    with session_scope(admin_factory) as s:
        used = list(
            s.scalars(
                select(LlmUsage.credential_id).where(
                    LlmUsage.workspace_id == workspace_id, LlmUsage.purpose == "key_api"
                )
            )
        )
    assert used == [uuid.UUID(first["id"]), uuid.UUID(second["id"])]


def test_keys_serve_their_job_first_then_all_jobs(
    new_client: Any, admin_factory: Factory, worker_factory: Factory
) -> None:
    owner = new_client()
    assert register(owner, new_email()).status_code == 201
    base = _base(owner)

    def add(label: str, job: str | None) -> str:
        body = {
            "provider": "gemini",
            "label": label,
            "model": "gemini/m",
            "key": f"key-{label}-1234",
        }
        if job:
            body["job"] = job
        created = owner.post(base, json=body, headers=csrf(owner))
        assert created.status_code == 201, created.text
        return str(created.json()["id"])

    everything = add("all", None)
    planner = add("plan", "planning")
    add("build", "building")
    listing = owner.get(base).json()
    assert [j["id"] for j in listing["jobs"]] == ["planning", "building", "fixing", "reviewing"]

    store = key_store.DatabaseKeyStore(worker_factory, TEST_MODEL_KEYS_MASTER)
    workspace_id = uuid.UUID(my_workspace(owner))
    planning = store.chain(workspace_id, "planning")
    assert [str(e.credential_id) for e in planning.entries] == [planner, everything]
    assert [str(e.credential_id) for e in store.chain(workspace_id, "fixing").entries] == [
        everything
    ]

    # Without an all-jobs key, a job no key covers uses the platform's key.
    owner.patch(f"{base}/{everything}", json={"job": "reviewing"}, headers=csrf(owner))
    assert store.chain(workspace_id, "fixing").configured is False
    assert store.chain(workspace_id, "planning").configured is True
    bad = owner.patch(f"{base}/{planner}", json={"job": "coding"}, headers=csrf(owner))
    assert bad.status_code == 422
