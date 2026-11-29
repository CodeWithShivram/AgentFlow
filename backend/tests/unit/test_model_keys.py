"""Workspace model keys (ADR-0082): encryption, error classification and gateway failover."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from litellm import exceptions as litellm_exceptions
from pydantic import BaseModel

from app.llm import keys
from app.llm.gateway import (
    KeyChain,
    KeyEntry,
    ModelCallFailedError,
    ModelGateway,
    rest_until,
)
from app.llm.litellm_adapter import classify
from app.llm.mock import MockModelAdapter
from app.llm.types import (
    CallContext,
    ChatMessage,
    KeyFailureError,
    ModelRequest,
    ModelResponse,
    TransientModelError,
)
from app.services.usage import CallRecord
from tests.conftest import TEST_MODEL_KEYS_MASTER, make_settings

WS, CRED = uuid.uuid4(), uuid.uuid4()
NOW = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)
REQUEST = ModelRequest(purpose="key_unit", messages=[ChatMessage(role="user", content="hi")])


# --- encryption -------------------------------------------------------------------------------


def _seal(key: str = "sk-secret-123456") -> str:
    return keys.encrypt(
        TEST_MODEL_KEYS_MASTER, workspace_id=WS, credential_id=CRED, provider="openai", key=key
    )


def test_keys_round_trip_and_are_never_stored_in_clear() -> None:
    sealed = _seal()
    assert sealed.startswith("v1:") and "sk-secret" not in sealed
    assert _seal() != sealed  # a fresh nonce every time
    plain = keys.decrypt(
        TEST_MODEL_KEYS_MASTER, workspace_id=WS, credential_id=CRED, provider="openai", value=sealed
    )
    assert plain == "sk-secret-123456"


@pytest.mark.parametrize(
    "where",
    [
        {"workspace_id": uuid.uuid4(), "credential_id": CRED, "provider": "openai"},
        {"workspace_id": WS, "credential_id": uuid.uuid4(), "provider": "openai"},
        {"workspace_id": WS, "credential_id": CRED, "provider": "anthropic"},
    ],
)
def test_a_value_moved_to_another_row_workspace_or_provider_does_not_decrypt(
    where: dict[str, object],
) -> None:
    with pytest.raises(keys.KeyDecryptionError):
        keys.decrypt(TEST_MODEL_KEYS_MASTER, value=_seal(), **where)  # type: ignore[arg-type]


def test_another_master_key_or_none_cannot_decrypt() -> None:
    with pytest.raises(keys.KeyDecryptionError):
        keys.decrypt(
            keys.new_master_key(), workspace_id=WS, credential_id=CRED, provider="openai",
            value=_seal(),
        )  # fmt: skip
    with pytest.raises(keys.KeyStorageUnavailableError):
        keys.encrypt(None, workspace_id=WS, credential_id=CRED, provider="openai", key="x" * 10)


def test_hints_and_model_names() -> None:
    assert keys.hint("sk-abcdefgh1234") == "…1234" and keys.hint("short") == "…"
    assert keys.valid_model("gemini", "gemini/gemini-3.5-flash-lite")
    assert not keys.valid_model("gemini", "anthropic/claude-sonnet-5-5")
    assert not keys.valid_model("mistral", "mistral/large")
    assert not keys.valid_model("openai", "openai/")


# --- classification ---------------------------------------------------------------------------


def _error(kind: type[Exception], message: str = "boom") -> Exception:
    return kind(message=message, llm_provider="openai", model="openai/gpt")  # type: ignore[call-arg]


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (_error(litellm_exceptions.RateLimitError), keys.KEY_RATE_LIMITED),
        (_error(litellm_exceptions.RateLimitError, "insufficient_quota"), keys.KEY_QUOTA_EXHAUSTED),
        (_error(litellm_exceptions.AuthenticationError), keys.KEY_INVALID),
        (_error(litellm_exceptions.NotFoundError), keys.MODEL_NOT_FOUND),
        (
            _error(litellm_exceptions.BadRequestError, "Your credit balance is too low"),
            keys.KEY_QUOTA_EXHAUSTED,
        ),
    ],
)
def test_key_problems_are_key_failures(error: Exception, expected: str) -> None:
    mapped = classify(error)
    assert isinstance(mapped, KeyFailureError) and mapped.code == expected


def test_overloads_are_transient_and_bad_requests_fail_everywhere() -> None:
    assert isinstance(classify(_error(litellm_exceptions.InternalServerError)), TransientModelError)
    assert classify(_error(litellm_exceptions.BadRequestError, "invalid messages")) is None
    assert classify(_error(litellm_exceptions.ContextWindowExceededError)) is None


def test_rests_follow_the_code_and_cap_the_providers_hint() -> None:
    assert rest_until(keys.KEY_QUOTA_EXHAUSTED, None, NOW) == NOW + timedelta(hours=1)
    assert rest_until(keys.KEY_RATE_LIMITED, 30, NOW) == NOW + timedelta(seconds=30)
    assert rest_until(keys.KEY_RATE_LIMITED, 99999, NOW) == NOW + keys.MAX_RATE_LIMIT_REST
    assert rest_until(keys.KEY_RATE_LIMITED, None, NOW) == NOW + timedelta(minutes=1)


# --- gateway failover -------------------------------------------------------------------------


class FakeStore:
    def __init__(self, chain: KeyChain) -> None:
        self._chain = chain
        self.rests: list[tuple[uuid.UUID, str]] = []
        self.uses: list[uuid.UUID] = []
        self.jobs: list[str] = []

    def chain(self, workspace_id: uuid.UUID, job: str) -> KeyChain:
        self.jobs.append(job)
        return self._chain

    def rest(self, credential_id: uuid.UUID, code: str, until: datetime) -> None:
        self.rests.append((credential_id, code))

    def used(self, credential_id: uuid.UUID) -> None:
        self.uses.append(credential_id)


def _entry(provider: str, model: str, key: str) -> KeyEntry:
    return KeyEntry(credential_id=uuid.uuid4(), provider=provider, model=model, api_key=key)


A = _entry("anthropic", "anthropic/claude-a", "key-a-0001")
B = _entry("anthropic", "anthropic/claude-a", "key-b-0002")
C = _entry("openai", "openai/gpt-c", "key-c-0003")


def _gateway(store: FakeStore, adapter: MockModelAdapter) -> tuple[ModelGateway, list[CallRecord]]:
    records: list[CallRecord] = []

    def record(entry: CallRecord) -> uuid.UUID:
        records.append(entry)
        return uuid.uuid4()

    gateway = ModelGateway(
        make_settings(model_transient_retries=1),
        adapter,
        record,
        sleep=lambda _s: None,
        key_store=store,
        now=lambda: NOW,
    )
    return gateway, records


def test_a_resting_key_hands_over_to_the_next_in_order() -> None:
    adapter = MockModelAdapter({"key_unit": "fine"})
    adapter.script("key_unit", KeyFailureError(keys.KEY_QUOTA_EXHAUSTED))
    adapter.script("key_unit", KeyFailureError(keys.KEY_RATE_LIMITED, 20))
    store = FakeStore(KeyChain(configured=True, entries=[A, B, C]))
    gateway, records = _gateway(store, adapter)

    response: ModelResponse[BaseModel] = gateway.complete(CallContext(workspace_id=WS), REQUEST)

    assert response.text == "fine" and response.provider == "openai"
    assert adapter.calls == [
        ("anthropic/claude-a", "key-a-0001"),
        ("anthropic/claude-a", "key-b-0002"),
        ("openai/gpt-c", "key-c-0003"),
    ]
    assert store.rests == [
        (A.credential_id, keys.KEY_QUOTA_EXHAUSTED),
        (B.credential_id, keys.KEY_RATE_LIMITED),
    ]
    assert store.uses == [C.credential_id]
    # Every attempt is recorded with the key and provider that made it.
    assert [(r.credential_id, r.provider, r.error_code) for r in records] == [
        (A.credential_id, "anthropic", keys.KEY_QUOTA_EXHAUSTED),
        (B.credential_id, "anthropic", keys.KEY_RATE_LIMITED),
        (C.credential_id, "openai", None),
    ]


def test_a_transient_failure_retries_the_same_key_before_moving_on() -> None:
    adapter = MockModelAdapter({"key_unit": "fine"})
    adapter.script("key_unit", TransientModelError("x"))
    store = FakeStore(KeyChain(configured=True, entries=[A, C]))
    gateway, _ = _gateway(store, adapter)
    gateway.complete(CallContext(workspace_id=WS), REQUEST)
    assert [key for _m, key in adapter.calls] == ["key-a-0001", "key-a-0001"]
    assert store.rests == []  # overloads are not the key's fault


def test_errors_that_fail_with_any_key_do_not_fail_over() -> None:
    adapter = MockModelAdapter({"key_unit": "fine"})
    adapter.script("key_unit", ValueError("malformed request"))
    store = FakeStore(KeyChain(configured=True, entries=[A, C]))
    gateway, _ = _gateway(store, adapter)
    with pytest.raises(ModelCallFailedError):
        gateway.complete(CallContext(workspace_id=WS), REQUEST)
    assert len(adapter.calls) == 1 and store.rests == []


def test_configured_keys_never_fall_back_to_the_platform_key() -> None:
    adapter = MockModelAdapter({"key_unit": "fine"})
    gateway, _ = _gateway(FakeStore(KeyChain(configured=True, entries=[])), adapter)
    with pytest.raises(ModelCallFailedError, match="resting or disabled"):
        gateway.complete(CallContext(workspace_id=WS), REQUEST)
    assert adapter.calls == []


def test_without_workspace_keys_the_platform_key_is_used_as_before() -> None:
    adapter = MockModelAdapter({"key_unit": "fine"})
    gateway, records = _gateway(FakeStore(KeyChain(configured=False, entries=[])), adapter)
    gateway.complete(CallContext(workspace_id=WS), REQUEST)
    assert adapter.calls == [("mock-1", None)]
    assert records[0].credential_id is None and records[0].provider == "mock"


def test_a_key_test_tries_one_key_and_reports_its_code() -> None:
    adapter = MockModelAdapter({"key_unit": "fine"})
    adapter.script("key_unit", KeyFailureError(keys.KEY_INVALID))
    store = FakeStore(KeyChain(configured=True, entries=[A, C]))
    gateway, _ = _gateway(store, adapter)
    assert gateway.try_key(CallContext(workspace_id=WS), REQUEST, A) == keys.KEY_INVALID
    assert gateway.try_key(CallContext(workspace_id=WS), REQUEST, A) is None
    assert store.rests == []  # a test never rests the key


def test_the_platform_key_still_retries_a_rate_limit_but_not_a_rejected_key() -> None:
    adapter = MockModelAdapter({"key_unit": "fine"})
    adapter.script("key_unit", KeyFailureError(keys.KEY_RATE_LIMITED))
    gateway, _ = _gateway(FakeStore(KeyChain(configured=False, entries=[])), adapter)
    assert gateway.complete(CallContext(workspace_id=WS), REQUEST).text == "fine"
    assert len(adapter.calls) == 2

    adapter.script("key_unit", KeyFailureError(keys.KEY_INVALID))
    with pytest.raises(ModelCallFailedError):
        gateway.complete(CallContext(workspace_id=WS), REQUEST)
    assert len(adapter.calls) == 3


# --- per-job models (ADR-0083) ----------------------------------------------------------------


def test_the_platform_key_uses_the_jobs_model_else_model_name() -> None:
    settings = make_settings(
        model_name="gemini/gemini-3.5-flash-lite",
        model_job_models={"planning": "gemini/gemini-3.5-pro"},
    )
    gateway = ModelGateway(settings, MockModelAdapter(), lambda _r: uuid.uuid4())
    assert gateway.resolve_model("planning") == "gemini/gemini-3.5-pro"
    assert gateway.resolve_model("building") == "gemini/gemini-3.5-flash-lite"
    assert gateway.resolve_model("default") == "gemini/gemini-3.5-flash-lite"


@pytest.mark.parametrize(
    ("jobs", "message"),
    [
        ({"coding": "gemini/x"}, "unknown jobs"),
        ({"planning": "anthropic/claude"}, "must be a gemini/ model"),
    ],
)
def test_job_models_are_known_jobs_on_the_platform_keys_provider(
    jobs: dict[str, str], message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        make_settings(model_name="gemini/gemini-3.5-flash-lite", model_job_models=jobs)


def test_calls_ask_the_store_for_their_job() -> None:
    adapter = MockModelAdapter({"key_unit": "fine"})
    store = FakeStore(KeyChain(configured=True, entries=[A]))
    gateway, _ = _gateway(store, adapter)
    planning = REQUEST.model_copy(update={"profile": "planning"})
    gateway.complete(CallContext(workspace_id=WS), planning)
    assert store.jobs == ["planning"]
