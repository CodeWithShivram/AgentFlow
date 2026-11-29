"""The model gateway (ADR-0013). Every language-model call goes through `ModelGateway.complete`.

- Runs in Celery workers only (synchronous); the API never waits on a model.
- Resolves the model from the request's profile and the configured provider.
- Records one `llm_usage` row per call — succeeded, failed or invalid output — with the usage
  the provider reported. Costs are not computed here (Phase 7 pricing snapshots).
- Treats model output as untrusted: structured output must validate against the requested
  Pydantic schema, or the call fails with ModelOutputInvalidError.
- Logs metadata only; prompts and outputs are never logged or stored in the usage record.
"""

import logging
import os
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from functools import partial
from typing import Protocol

from pydantic import BaseModel, ValidationError

from app.core.config import Settings, get_settings
from app.db.sync_session import get_worker_session_factory
from app.llm import keys
from app.llm.mock import MockModelAdapter
from app.llm.types import (
    CallContext,
    KeyFailureError,
    ModelAdapter,
    ModelRequest,
    ModelResponse,
    ProviderUsage,
    TransientModelError,
)
from app.models import LlmCallStatus
from app.services.usage import CallRecord, record_model_call

logger = logging.getLogger("agentflow.llm")


class ModelGatewayError(Exception):
    code = "MODEL_ERROR"


class UnknownModelProfileError(ModelGatewayError):
    code = "UNKNOWN_MODEL_PROFILE"


class ModelCallFailedError(ModelGatewayError):
    code = "MODEL_CALL_FAILED"


class ModelOutputInvalidError(ModelGatewayError):
    code = "MODEL_OUTPUT_INVALID"


class _TransientCallError(Exception):
    """One attempt failed transiently; `complete` decides whether to try again (ADR-0066)."""


class _KeyFailure(Exception):
    """One attempt's key cannot serve calls for now (ADR-0082)."""

    def __init__(self, code: str, retry_after: float | None) -> None:
        super().__init__(code)
        self.code = code
        self.retry_after = retry_after


@dataclass(frozen=True)
class KeyEntry:
    """One usable workspace key, decrypted for this call only (ADR-0082)."""

    credential_id: uuid.UUID
    provider: str
    model: str
    api_key: str = field(repr=False)


@dataclass(frozen=True)
class KeyChain:
    """A workspace's keys for a call's job: `configured` when an enabled key covers the job
    (then only its keys are used, never the platform's); `entries` are those not resting: keys
    used for this job first, then keys for all jobs, each in the workspace's order (ADR-0083)."""

    configured: bool
    entries: list[KeyEntry]


class KeyStore(Protocol):
    def chain(self, workspace_id: uuid.UUID, job: str) -> KeyChain: ...

    def rest(self, credential_id: uuid.UUID, code: str, until: datetime) -> None: ...

    def used(self, credential_id: uuid.UUID) -> None: ...


def rest_until(code: str, retry_after: float | None, now: datetime) -> datetime:
    """When a failed key may be tried again: the provider's hint for rate limits (capped), else
    the code's fixed rest (`keys.COOLDOWNS`)."""
    if code == keys.KEY_RATE_LIMITED and retry_after is not None:
        hint = timedelta(seconds=max(1.0, retry_after))
        return now + min(hint, keys.MAX_RATE_LIMIT_REST)
    return now + keys.COOLDOWNS.get(code, keys.COOLDOWNS[keys.KEY_RATE_LIMITED])


# The usage record's error code for a transient provider failure.
MODEL_UNAVAILABLE = "MODEL_UNAVAILABLE"
# Purpose of an admin's key test (ADR-0082): a tiny call, recorded like any other.
KEY_TEST_PURPOSE = "credential_test"
TRANSIENT_BACKOFF_SECONDS = 2.0


def create_adapter(settings: Settings) -> ModelAdapter:
    """The adapter for MODEL_PROVIDER. LiteLLM is imported only when it is configured."""
    if settings.model_provider == "litellm":
        from app.llm.litellm_adapter import LiteLLMAdapter

        return LiteLLMAdapter(settings)
    return MockModelAdapter()


UsageRecorder = Callable[[CallRecord], uuid.UUID]


class ModelCaller(Protocol):
    """What agents call: the gateway itself, or the runner's per-attempt wrapper around it that
    stops a cancelled attempt before its next call (ADR-0029)."""

    def complete[T: BaseModel](
        self,
        context: CallContext,
        request: ModelRequest,
        response_format: type[T] | None = None,
    ) -> ModelResponse[T]: ...


class ModelGateway:
    def __init__(
        self,
        settings: Settings,
        adapter: ModelAdapter,
        record_usage: UsageRecorder,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
        key_store: KeyStore | None = None,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        """`record_usage` persists one call record; workers bind it to their session factory.
        `key_store` gives each workspace's own keys (ADR-0082); without it, or for a workspace
        with no enabled keys, every call uses the platform's MODEL_API_KEY as before."""
        self._settings = settings
        self._adapter = adapter
        self._record_usage = record_usage
        self._clock = clock
        self._sleep = sleep
        self._keys = key_store
        self._now = now

    def resolve_model(self, profile: str) -> str:
        """The platform key's model for a job (ADR-0083): MODEL_JOB_MODELS, else MODEL_NAME."""
        if profile != "default" and profile not in keys.JOBS:
            raise UnknownModelProfileError(f"unknown model profile {profile!r}")
        return self._settings.model_job_models.get(profile) or self._settings.model_name

    def complete[T: BaseModel](
        self,
        context: CallContext,
        request: ModelRequest,
        response_format: type[T] | None = None,
    ) -> ModelResponse[T]:
        if self._keys is not None:
            if request.profile != "default" and request.profile not in keys.JOBS:
                raise UnknownModelProfileError(f"unknown model profile {request.profile!r}")
            chain = self._keys.chain(context.workspace_id, request.profile)
            if chain.configured:
                return self._complete_with_keys(
                    context, request, response_format, chain, self._keys
                )
        primary = self.resolve_model(request.profile)
        fallback = self._settings.model_fallback_name
        models = [primary, *([fallback] if fallback and fallback != primary else [])]
        tries = self._settings.model_transient_retries + 1
        attempts = [model for model in models for _ in range(tries)]
        for number, model in enumerate(attempts, start=1):
            try:
                return self._complete_once(context, request, response_format, model)
            except _KeyFailure as failure:
                # The platform key: a rate limit is retried as before; other key problems fail.
                if failure.code != keys.KEY_RATE_LIMITED or number == len(attempts):
                    raise ModelCallFailedError(
                        f"{self._provider_for(model)} key cannot serve {request.purpose!r}"
                    ) from None
                if attempts[number] == model:
                    self._sleep(TRANSIENT_BACKOFF_SECONDS * (number % tries or tries))
            except _TransientCallError:
                if number == len(attempts):
                    raise ModelCallFailedError(
                        f"{self._adapter.provider} unavailable for {request.purpose!r}"
                    ) from None
                # Short backoff before the same model again; none before switching models.
                if attempts[number] == model:
                    self._sleep(TRANSIENT_BACKOFF_SECONDS * (number % tries or tries))
        raise AssertionError("unreachable")  # pragma: no cover

    def _provider_for(self, model: str) -> str:
        """The provider of `model` (the fallback may be another provider's); adapters without
        routing knowledge report their own."""
        provider_for = getattr(self._adapter, "provider_for", None)
        return str(provider_for(model)) if callable(provider_for) else self._adapter.provider

    def _complete_with_keys[T: BaseModel](
        self,
        context: CallContext,
        request: ModelRequest,
        response_format: type[T] | None,
        chain: KeyChain,
        store: KeyStore,
    ) -> ModelResponse[T]:
        """The workspace's keys in order (ADR-0082). A key that cannot serve calls (rate limit,
        no credit, rejected, unknown model) rests and the next is tried; a transient failure is
        retried on the same key first. Errors that would fail with any key are raised at once."""
        tries = self._settings.model_transient_retries + 1
        for entry in chain.entries:
            for attempt in range(tries):
                try:
                    response = self._complete_once(
                        context, request, response_format, entry.model, key=entry
                    )
                except _KeyFailure as failure:
                    store.rest(
                        entry.credential_id,
                        failure.code,
                        rest_until(failure.code, failure.retry_after, self._now()),
                    )
                    break
                except _TransientCallError:
                    if attempt + 1 < tries:
                        self._sleep(TRANSIENT_BACKOFF_SECONDS * (attempt + 1))
                    continue
                store.used(entry.credential_id)
                return response
        raise ModelCallFailedError(
            "no workspace model key could serve the call"
            if chain.entries
            else "every workspace model key is resting or disabled"
        )

    def try_key[T: BaseModel](
        self, context: CallContext, request: ModelRequest, entry: KeyEntry
    ) -> str | None:
        """One recorded call with `entry` only (an admin's key test): None when it worked,
        else the usage error code. Never rests the key; the test result says what happened."""
        try:
            self._complete_once(context, request, None, entry.model, key=entry)
        except _KeyFailure as failure:
            return failure.code
        except _TransientCallError:
            return MODEL_UNAVAILABLE
        except ModelGatewayError as error:
            return error.code
        return None

    def _complete_once[T: BaseModel](
        self,
        context: CallContext,
        request: ModelRequest,
        response_format: type[T] | None,
        model: str,
        key: KeyEntry | None = None,
    ) -> ModelResponse[T]:
        """One provider call on `model`, recorded whatever its outcome (ADR-0013). With `key`,
        the call uses that workspace key and the record names it (ADR-0082)."""
        provider = key.provider if key is not None else self._provider_for(model)
        started = self._clock()

        def record(
            status: LlmCallStatus,
            usage: ProviderUsage | None,
            provider_request_id: str | None,
            error_code: str | None,
        ) -> CallRecord:
            return CallRecord(
                context=context,
                purpose=request.purpose,
                provider=provider,
                model=model,
                status=status,
                usage=usage,
                provider_request_id=provider_request_id,
                error_code=error_code,
                latency_ms=max(0, round((self._clock() - started) * 1000)),
                credential_id=key.credential_id if key is not None else None,
            )

        try:
            if key is not None:
                result = self._adapter.complete(
                    request, model=model, response_format=response_format, api_key=key.api_key
                )
            else:
                result = self._adapter.complete(
                    request, model=model, response_format=response_format
                )
        except KeyFailureError as exc:
            entry_record = record(LlmCallStatus.FAILED, None, None, exc.code)
            self._record_usage(entry_record)
            self._log(entry_record, error=exc.code)
            raise _KeyFailure(exc.code, exc.retry_after) from exc
        except TransientModelError as exc:
            entry = record(LlmCallStatus.FAILED, None, None, MODEL_UNAVAILABLE)
            self._record_usage(entry)
            self._log(entry, error=str(exc)[:100] or type(exc).__name__)
            raise _TransientCallError from exc
        except Exception as exc:
            entry = record(LlmCallStatus.FAILED, None, None, ModelCallFailedError.code)
            self._record_usage(entry)
            self._log(entry, error=type(exc).__name__)
            raise ModelCallFailedError(f"{provider} call failed for {request.purpose!r}") from exc

        parsed: T | None = None
        if response_format is not None:
            try:
                parsed = response_format.model_validate_json(result.text)
            except ValidationError as exc:
                entry = record(
                    LlmCallStatus.INVALID_OUTPUT,
                    result.usage,
                    result.provider_request_id,
                    ModelOutputInvalidError.code,
                )
                self._record_usage(entry)
                self._log(entry, error="ValidationError")
                # The message names the schema only; it never echoes the model's output.
                raise ModelOutputInvalidError(
                    f"output for {request.purpose!r} does not match {response_format.__name__}"
                ) from exc

        entry = record(LlmCallStatus.SUCCEEDED, result.usage, result.provider_request_id, None)
        usage_id = self._record_usage(entry)
        self._log(entry)
        return ModelResponse(
            text=result.text,
            parsed=parsed,
            usage=result.usage,
            provider=provider,
            model=model,
            usage_id=usage_id,
            provider_request_id=result.provider_request_id,
        )

    @staticmethod
    def _log(entry: CallRecord, error: str | None = None) -> None:
        usage = entry.usage
        logger.info(
            "model call",
            extra={
                "purpose": entry.purpose,
                "provider": entry.provider,
                "model": entry.model,
                "status": entry.status.value,
                "latency_ms": entry.latency_ms,
                "input_tokens": usage.input_tokens if usage else None,
                "output_tokens": usage.output_tokens if usage else None,
                "workspace_id": str(entry.context.workspace_id),
                "workflow_id": str(entry.context.workflow_id)
                if entry.context.workflow_id
                else None,
                "task_id": str(entry.context.task_id) if entry.context.task_id else None,
                "error": error,
            },
        )


_process_gateway: dict[int, ModelGateway] = {}


def get_model_gateway() -> ModelGateway:
    """The gateway of the current worker process, created lazily (like its DB engine)."""
    pid = os.getpid()
    if pid not in _process_gateway:
        settings = get_settings()
        _process_gateway.clear()
        from app.llm.key_store import DatabaseKeyStore  # it imports this module

        factory = get_worker_session_factory()
        recorder = partial(record_model_call, factory)
        master = settings.model_keys_master_key
        store = DatabaseKeyStore(factory, master.get_secret_value() if master else None)
        _process_gateway[pid] = ModelGateway(
            settings, create_adapter(settings), recorder, key_store=store
        )
    return _process_gateway[pid]
