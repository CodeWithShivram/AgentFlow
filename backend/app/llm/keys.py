"""Workspace model keys (Step 9.38, ADR-0082): encryption at rest, providers and failover rules.

Imports no provider SDK, so the API may use it (to encrypt and validate); only workers decrypt.

- Keys are encrypted with AES-256-GCM under MODEL_KEYS_MASTER_KEY. The associated data binds a
  ciphertext to its workspace, row and provider, so a stored value copied to another row or
  workspace does not decrypt. Values are "v1:" + URL-safe base64(nonce || ciphertext).
- Clients only ever see a hint (the last four characters); keys are never returned or logged.
- Failover codes say why a key could not serve a call and how long it rests (`COOLDOWNS`).
  Errors that would fail the same way with any key (a malformed request, a too-long prompt) are
  not failover codes: the gateway fails the call instead of trying the next key.
"""

import base64
import os
import re
import sys
import uuid
from datetime import timedelta

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

VERSION = "v1"
_NONCE_BYTES = 12

# Providers a workspace may add keys for, with the LiteLLM prefix their models use.
PROVIDERS: dict[str, str] = {
    "gemini": "Google Gemini",
    "anthropic": "Anthropic",
    "openai": "OpenAI",
}
_MODEL = re.compile(r"^[a-z][a-z0-9_-]*/[A-Za-z0-9][A-Za-z0-9._:/-]{0,180}$")

# Why a key could not serve a call (usage error codes) and how long it rests before it is tried
# again. A person replacing the key clears its rest.
KEY_RATE_LIMITED = "KEY_RATE_LIMITED"
KEY_QUOTA_EXHAUSTED = "KEY_QUOTA_EXHAUSTED"
KEY_INVALID = "KEY_INVALID"
MODEL_NOT_FOUND = "MODEL_NOT_FOUND"
COOLDOWNS: dict[str, timedelta] = {
    KEY_RATE_LIMITED: timedelta(minutes=1),
    KEY_QUOTA_EXHAUSTED: timedelta(hours=1),
    KEY_INVALID: timedelta(hours=24),
    MODEL_NOT_FOUND: timedelta(hours=24),
}
MAX_RATE_LIMIT_REST = timedelta(minutes=15)

# The jobs a model call does (ADR-0083), carried as the request's profile. Each may have its own
# model: in MODEL_JOB_MODELS for the platform key, or a workspace key "used for" it.
PLANNING = "planning"
BUILDING = "building"
FIXING = "fixing"
REVIEWING = "reviewing"
JOBS: dict[str, str] = {
    PLANNING: "Planning",
    BUILDING: "Building",
    FIXING: "Fixing",
    REVIEWING: "Reviewing",
}


class KeyStorageUnavailableError(Exception):
    """MODEL_KEYS_MASTER_KEY is not configured."""


class KeyDecryptionError(Exception):
    """A stored key does not decrypt (wrong master key, or the value was moved or changed)."""


def valid_model(provider: str, model: str) -> bool:
    """A LiteLLM model string of this provider, e.g. `gemini/gemini-3.5-flash-lite`."""
    return (
        provider in PROVIDERS and model.startswith(f"{provider}/") and bool(_MODEL.fullmatch(model))
    )


def hint(key: str) -> str:
    """What people see of a key: its last four characters."""
    return f"…{key[-4:]}" if len(key) >= 8 else "…"


def _cipher(master_key: str | None) -> AESGCM:
    if not master_key:
        raise KeyStorageUnavailableError()
    return AESGCM(base64.urlsafe_b64decode(master_key))


def _associated(workspace_id: uuid.UUID, credential_id: uuid.UUID, provider: str) -> bytes:
    return f"agentflow-model-key:{VERSION}:{workspace_id}:{credential_id}:{provider}".encode()


def encrypt(
    master_key: str | None,
    *,
    workspace_id: uuid.UUID,
    credential_id: uuid.UUID,
    provider: str,
    key: str,
) -> str:
    nonce = os.urandom(_NONCE_BYTES)
    sealed = _cipher(master_key).encrypt(
        nonce, key.encode(), _associated(workspace_id, credential_id, provider)
    )
    return f"{VERSION}:" + base64.urlsafe_b64encode(nonce + sealed).decode()


def decrypt(
    master_key: str | None,
    *,
    workspace_id: uuid.UUID,
    credential_id: uuid.UUID,
    provider: str,
    value: str,
) -> str:
    version, _, payload = value.partition(":")
    if version != VERSION:
        raise KeyDecryptionError()
    try:
        raw = base64.urlsafe_b64decode(payload)
        plain = _cipher(master_key).decrypt(
            raw[:_NONCE_BYTES],
            raw[_NONCE_BYTES:],
            _associated(workspace_id, credential_id, provider),
        )
    except (InvalidTag, ValueError) as error:
        raise KeyDecryptionError() from error
    return plain.decode()


def new_master_key() -> str:
    return base64.urlsafe_b64encode(os.urandom(32)).decode()


if __name__ == "__main__":  # pragma: no cover (operator tool)
    if sys.argv[1:] == ["new-master-key"]:
        sys.stdout.write(new_master_key() + "\n")
    else:
        sys.stderr.write("usage: python -m app.llm.keys new-master-key\n")
        sys.exit(2)
