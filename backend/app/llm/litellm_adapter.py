"""The LiteLLM provider adapter (ADR-0020): real models behind the model gateway.

Imported only when MODEL_PROVIDER=litellm, by worker processes. The gateway still owns usage
records, output validation and logging; this adapter only translates a request and reports what
the provider returned.

Hardening:
- LiteLLM is put in offline mode before it is imported, so it never fetches price maps,
  tokenizers or anything else on its own. Its cost estimates are never read (costs stay NULL
  until Phase 7 pricing).
- No logging integrations, message logging or debug output; LiteLLM's loggers go through the
  application's redacting JSON handler at WARNING.
- The API key comes only from Settings and is passed on each call. LiteLLM's own retries are
  off: each billed request is one gateway call and one usage record.
"""

import logging
import os
import re
import warnings
from collections.abc import Callable
from typing import Any

# LiteLLM reads these when it is imported; this module is the only place they are set.
os.environ["LITELLM_OFFLINE_MODE"] = "true"
os.environ["LITELLM_LOCAL_MODEL_COST_MAP"] = "true"
# Pydantic warns about `ReadOnly` items in LiteLLM's internal TypedDicts on first use. Only
# that exact message is silenced; it says nothing about AgentFlow data.
warnings.filterwarnings(
    "ignore",
    message=r"Items? .* on TypedDict class '\w+' (is|are) using the `ReadOnly` qualifier",
    category=UserWarning,
)

import litellm  # noqa: E402
from litellm import exceptions as litellm_exceptions  # noqa: E402
from pydantic import BaseModel  # noqa: E402

from app.core.config import Settings  # noqa: E402
from app.llm import keys  # noqa: E402
from app.llm.types import (  # noqa: E402
    AdapterResult,
    KeyFailureError,
    ModelRequest,
    ProviderUsage,
    TransientModelError,
)

_LITELLM_LOGGERS = ("LiteLLM", "LiteLLM Router", "LiteLLM Proxy")
# Usage fields recorded as columns; everything else the provider reported goes to `other`.
_COLUMN_FIELDS = {"prompt_tokens", "completion_tokens"}


def _harden_litellm() -> None:
    litellm.turn_off_message_logging = True
    litellm.suppress_debug_info = True
    litellm.disable_hf_tokenizer_download = True
    litellm.callbacks = []
    litellm.success_callback = []
    litellm.failure_callback = []
    for name in _LITELLM_LOGGERS:
        logger = logging.getLogger(name)
        logger.handlers.clear()
        logger.setLevel(logging.WARNING)
        logger.propagate = True


_harden_litellm()


# Provider failures that may succeed later (ADR-0066): 503 overloaded, 500, timeouts and lost
# connections. Rate limits and key problems are KeyFailureErrors (ADR-0082); bad requests fail.
_TRANSIENT = (
    litellm_exceptions.ServiceUnavailableError,
    litellm_exceptions.InternalServerError,
    litellm_exceptions.Timeout,
    litellm_exceptions.APIConnectionError,
)
# Words providers use when a key has no credit or quota left (OpenAI `insufficient_quota`,
# Anthropic "credit balance is too low", Gemini quota messages).
_OUT_OF_CREDIT = re.compile(
    r"insufficient_quota|credit balance|billing|exceeded your current quota|quota exceeded",
    re.IGNORECASE,
)


def _retry_after(error: Exception) -> float | None:
    headers = getattr(getattr(error, "response", None), "headers", None)
    try:
        value = headers.get("retry-after") if headers is not None else None
        return float(value) if value is not None else None
    except (AttributeError, TypeError, ValueError):
        return None


def classify(error: Exception) -> Exception | None:
    """The gateway's view of a provider error: a KeyFailureError (this key or model cannot serve
    calls now), a TransientModelError (may succeed later), or None (the same with any key: a
    malformed request, a too-long prompt, a content policy refusal). Reads only the error's type
    and fixed markers in its message; the message itself is never kept."""
    text = str(error)
    if isinstance(error, litellm_exceptions.RateLimitError):
        if _OUT_OF_CREDIT.search(text):
            return KeyFailureError(keys.KEY_QUOTA_EXHAUSTED)
        return KeyFailureError(keys.KEY_RATE_LIMITED, _retry_after(error))
    if isinstance(error, litellm_exceptions.PaymentRequiredError):
        return KeyFailureError(keys.KEY_QUOTA_EXHAUSTED)
    if isinstance(
        error, (litellm_exceptions.AuthenticationError, litellm_exceptions.PermissionDeniedError)
    ):
        return KeyFailureError(keys.KEY_INVALID)
    if isinstance(error, litellm_exceptions.NotFoundError):
        return KeyFailureError(keys.MODEL_NOT_FOUND)
    if isinstance(error, litellm_exceptions.BadRequestError) and _OUT_OF_CREDIT.search(text):
        return KeyFailureError(keys.KEY_QUOTA_EXHAUSTED)  # Anthropic reports credit as a 400
    if isinstance(error, _TRANSIENT):
        return TransientModelError(type(error).__name__)
    return None


class ModelConfigurationError(ValueError):
    """MODEL_NAME is not a model LiteLLM can route."""


def _usage(response: Any) -> ProviderUsage:
    usage = getattr(response, "usage", None)
    if usage is None:
        return ProviderUsage(input_tokens=None, output_tokens=None)
    reported: dict[str, Any] = usage.model_dump(exclude_none=True)
    details = reported.get("prompt_tokens_details") or {}
    other = {k: v for k, v in reported.items() if k not in _COLUMN_FIELDS}
    # LiteLLM normalises provider usage; for some providers it fills missing counts with its
    # own tokenizer without marking them (ADR-0020), so the source is recorded with the counts.
    other["reported_via"] = "litellm"
    return ProviderUsage(
        input_tokens=reported.get("prompt_tokens"),
        output_tokens=reported.get("completion_tokens"),
        cached_input_tokens=details.get("cached_tokens"),
        other=other,
    )


# JSON Schema keywords that bound values rather than shape them. Lower bounds on sizes (minItems,
# minLength, minProperties) are kept: they are cheap for providers and tell the model that an
# answer may not be empty. Providers that compile the
# schema into a decoding constraint (e.g. Gemini) reject schemas with many such bounds ("too many
# states"), so they are left out of what the provider sees. The structure (types, properties,
# required fields, enums, references) is kept; every bound is still enforced by the gateway's
# Pydantic validation, and an invalid reply is retried with corrections (ADR-0055).
_BOUND_KEYWORDS = frozenset(
    {
        "maxLength", "maxItems", "maxProperties",
        "maximum", "minimum", "exclusiveMaximum", "exclusiveMinimum", "multipleOf",
        "pattern", "format", "uniqueItems", "title",
    }
)  # fmt: skip
# Keys under these are names (fields, definitions), never keywords.
_NAME_MAPS = frozenset({"properties", "$defs", "definitions", "patternProperties"})


def _relax(node: Any) -> Any:
    if isinstance(node, list):
        return [_relax(item) for item in node]
    if not isinstance(node, dict):
        return node
    relaxed: dict[str, Any] = {}
    for key, value in node.items():
        if key in _NAME_MAPS and isinstance(value, dict):
            relaxed[key] = {name: _relax(schema) for name, schema in value.items()}
        elif key not in _BOUND_KEYWORDS:
            relaxed[key] = _relax(value)
    return relaxed


def provider_schema(model: type[BaseModel]) -> dict[str, Any]:
    """The model's JSON Schema without value bounds, for the provider's structured output."""
    relaxed: dict[str, Any] = _relax(model.model_json_schema())
    return relaxed


class LiteLLMAdapter:
    def __init__(
        self, settings: Settings, completion: Callable[..., Any] = litellm.completion
    ) -> None:
        """`completion` is LiteLLM's; tests pass it with a `mock_response` to stay offline."""
        self._api_key = settings.model_api_key
        self._api_base = settings.model_api_base
        self._timeout = settings.model_timeout_seconds
        self._completion = completion
        try:
            _, provider, _, _ = litellm.get_llm_provider(
                settings.model_name, api_base=self._api_base
            )
        except Exception as exc:  # LiteLLM raises its own BadRequestError
            raise ModelConfigurationError(
                "MODEL_NAME is not a model LiteLLM can route (use e.g. 'anthropic/<model>')"
            ) from exc
        self._provider = str(provider)

    @property
    def provider(self) -> str:
        return self._provider

    def provider_for(self, model: str) -> str:
        """The provider LiteLLM routes `model` to (a fallback may be another provider's)."""
        try:
            _, provider, _, _ = litellm.get_llm_provider(model, api_base=self._api_base)
        except Exception:  # noqa: BLE001 (an unroutable model fails on the call itself)
            return self._provider
        return str(provider)

    def complete(
        self,
        request: ModelRequest,
        *,
        model: str,
        response_format: type[BaseModel] | None,
        api_key: str | None = None,
    ) -> AdapterResult:
        arguments: dict[str, Any] = {
            "model": model,
            "messages": [message.model_dump() for message in request.messages],
            "temperature": request.temperature,
            "max_tokens": request.max_output_tokens,
            "timeout": self._timeout,
            "max_retries": 0,
            "num_retries": 0,
            # Models differ in the settings they accept (some allow only temperature 1); an
            # unsupported setting is dropped instead of failing the call.
            "drop_params": True,
        }
        if api_key is not None:
            arguments["api_key"] = api_key  # a workspace key (ADR-0082)
        elif self._api_key is not None:
            arguments["api_key"] = self._api_key.get_secret_value()
        # MODEL_API_BASE belongs to the platform's own model, never to a workspace key's.
        if self._api_base is not None and api_key is None:
            arguments["api_base"] = self._api_base
        if response_format is not None and litellm.supports_response_schema(model=model):
            # Not strict: providers differ in the JSON Schema they accept. The gateway validates
            # the reply against the full Pydantic model either way.
            arguments["response_format"] = {
                "type": "json_schema",
                "json_schema": {
                    "name": response_format.__name__,
                    "schema": provider_schema(response_format),
                    "strict": False,
                },
            }
        try:
            response = self._completion(**arguments)
        except Exception as error:
            mapped = classify(error)
            if mapped is None:
                raise
            raise mapped from error
        content = response.choices[0].message.content
        return AdapterResult(
            text=content if isinstance(content, str) else "",
            usage=_usage(response),
            provider_request_id=getattr(response, "id", None),
        )
