"""The workers' store of workspace model keys (ADR-0082), behind the gateway's `KeyStore`.

Reads a workspace's enabled keys in order, decrypts the ones not resting for this call only, and
records rests and use in short transactions of their own (like usage records). A key that does
not decrypt (wrong master key, moved value) rests as KEY_INVALID instead of failing every call.
"""

import logging
import uuid
from collections.abc import Callable
from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session, sessionmaker

from app.db.sync_session import session_scope
from app.execution import outbox
from app.llm import keys
from app.llm.gateway import KEY_TEST_PURPOSE, KeyChain, KeyEntry, ModelGateway
from app.llm.mock import register_default
from app.llm.types import CallContext, ChatMessage, ModelRequest
from app.models import ModelCredential

logger = logging.getLogger("agentflow.model_keys")
# The mock provider answers key tests like a real model would.
register_default(KEY_TEST_PURPOSE, "OK")


class DatabaseKeyStore:
    def __init__(
        self,
        factory: sessionmaker[Session],
        master_key: str | None,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._factory = factory
        self._master_key = master_key
        self._now = now

    def chain(self, workspace_id: uuid.UUID, job: str) -> KeyChain:
        with session_scope(self._factory) as session:
            rows = list(
                session.execute(
                    select(
                        ModelCredential.id,
                        ModelCredential.workspace_id,
                        ModelCredential.provider,
                        ModelCredential.model,
                        ModelCredential.encrypted_key,
                        ModelCredential.cooldown_until,
                        ModelCredential.job,
                    )
                    .where(
                        ModelCredential.workspace_id == workspace_id,
                        ModelCredential.deleted_at.is_(None),
                        ModelCredential.enabled.is_(True),
                    )
                    .order_by(ModelCredential.position, ModelCredential.created_at)
                )
            )
            session.rollback()
        # Keys used for this job first, then keys for all jobs (ADR-0083); others never serve it.
        rows = [r for r in rows if r.job == job] + [r for r in rows if r.job is None]
        now = self._now()
        entries: list[KeyEntry] = []
        for row in rows:
            if row.cooldown_until is not None and row.cooldown_until > now:
                continue
            if row.encrypted_key is None:
                continue
            try:
                key = keys.decrypt(
                    self._master_key,
                    workspace_id=row.workspace_id,
                    credential_id=row.id,
                    provider=row.provider,
                    value=row.encrypted_key,
                )
            except (keys.KeyDecryptionError, keys.KeyStorageUnavailableError):
                logger.warning("model key does not decrypt", extra={"credential_id": str(row.id)})
                self.rest(row.id, keys.KEY_INVALID, now + keys.COOLDOWNS[keys.KEY_INVALID])
                continue
            entries.append(
                KeyEntry(credential_id=row.id, provider=row.provider, model=row.model, api_key=key)
            )
        return KeyChain(configured=bool(rows), entries=entries)

    def rest(self, credential_id: uuid.UUID, code: str, until: datetime) -> None:
        with session_scope(self._factory) as session:
            session.execute(
                update(ModelCredential)
                .where(ModelCredential.id == credential_id)
                .values(cooldown_until=until, last_error_code=code)
            )
            session.commit()
        logger.info(
            "model key resting",
            extra={"credential_id": str(credential_id), "code": code, "until": until.isoformat()},
        )

    def used(self, credential_id: uuid.UUID) -> None:
        with session_scope(self._factory) as session:
            session.execute(
                update(ModelCredential)
                .where(ModelCredential.id == credential_id)
                .values(last_used_at=self._now(), last_error_code=None, cooldown_until=None)
            )
            session.commit()


TEST_CONSUMER = "model_key.test"
_TEST_MESSAGES = [ChatMessage(role="user", content="Reply with the single word OK.")]


def run_key_test(
    factory: sessionmaker[Session],
    gateway: ModelGateway,
    master_key: str | None,
    *,
    event_id: uuid.UUID,
    workspace_id: uuid.UUID,
    credential_id: uuid.UUID,
) -> str:
    """An admin's key test (ADR-0082): one tiny recorded call with this key only, then OK or
    FAILED with a fixed code on the key. Idempotent on `event_id`; never rests the key."""
    with session_scope(factory) as session:
        if not outbox.record_consumed(session, event_id=event_id, consumer=TEST_CONSUMER):
            session.rollback()
            return "duplicate"
        row = session.get(ModelCredential, credential_id)
        if row is None or row.workspace_id != workspace_id or row.encrypted_key is None:
            session.commit()
            return "stale"
        provider, model, value = row.provider, row.model, row.encrypted_key
        session.commit()
    try:
        key = keys.decrypt(
            master_key,
            workspace_id=workspace_id,
            credential_id=credential_id,
            provider=provider,
            value=value,
        )
    except (keys.KeyDecryptionError, keys.KeyStorageUnavailableError):
        code: str | None = keys.KEY_INVALID
    else:
        code = gateway.try_key(
            CallContext(workspace_id=workspace_id),
            ModelRequest(purpose=KEY_TEST_PURPOSE, messages=_TEST_MESSAGES, max_output_tokens=16),
            KeyEntry(credential_id=credential_id, provider=provider, model=model, api_key=key),
        )
    with session_scope(factory) as session:
        session.execute(
            update(ModelCredential)
            .where(ModelCredential.id == credential_id)
            .values(
                test_status="OK" if code is None else "FAILED",
                test_error_code=code,
                tested_at=datetime.now(UTC),
            )
        )
        session.commit()
    return "ok" if code is None else f"failed:{code}"
