"""Managing a workspace's model keys (Step 9.38, ADR-0082). Admins only (the routes check the
role; row-level security scopes every query to the workspace).

The API encrypts keys and never decrypts them: model calls and key tests happen in workers.
Responses carry a hint, never the key. Deleting wipes the ciphertext and keeps the row, so usage
history still names the key; replacing a key clears its rest and test result.
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import AppError
from app.execution import outbox
from app.llm import keys
from app.models import ModelCredential
from app.schemas.model_keys import (
    ModelKeyCreate,
    ModelKeyResponse,
    ModelKeysResponse,
    ModelKeyUpdate,
    ProviderOption,
)
from app.services.authorization import WorkspaceAccess

MAX_KEYS = 50


class KeyStorageUnavailableError(AppError):
    status_code = 409
    code = "KEY_STORAGE_UNAVAILABLE"
    message = "Model keys cannot be stored: MODEL_KEYS_MASTER_KEY is not configured on the server."


class ModelKeyNotFoundError(AppError):
    status_code = 404
    code = "MODEL_KEY_NOT_FOUND"
    message = "Model key not found."


class ModelKeyLimitError(AppError):
    status_code = 409
    code = "MODEL_KEY_LIMIT_REACHED"
    message = "A workspace can have at most 50 model keys."


class ModelKeyInvalidError(AppError):
    status_code = 422
    code = "MODEL_KEY_INVALID"
    message = "The model must be a <provider>/<model> name of the key's provider."


class ModelKeyOrderInvalidError(AppError):
    status_code = 422
    code = "MODEL_KEY_ORDER_INVALID"
    message = "The order must list every model key of the workspace exactly once."


def _master(settings: Settings) -> str:
    master = settings.model_keys_master_key
    if master is None:
        raise KeyStorageUnavailableError()
    return master.get_secret_value()


def to_response(row: ModelCredential, now: datetime) -> ModelKeyResponse:
    resting = row.cooldown_until if row.cooldown_until and row.cooldown_until > now else None
    return ModelKeyResponse(
        id=row.id,
        provider=row.provider,
        label=row.label,
        model=row.model,
        key_hint=row.key_hint,
        position=row.position,
        job=row.job,
        enabled=row.enabled,
        resting_until=resting,
        last_error_code=row.last_error_code,
        last_used_at=row.last_used_at,
        test_status=row.test_status,
        test_error_code=row.test_error_code,
        tested_at=row.tested_at,
        created_at=row.created_at,
    )


async def _rows(session: AsyncSession, access: WorkspaceAccess) -> list[ModelCredential]:
    return list(
        (
            await session.execute(
                select(ModelCredential)
                .where(
                    ModelCredential.workspace_id == access.workspace_id,
                    ModelCredential.deleted_at.is_(None),
                )
                .order_by(ModelCredential.position, ModelCredential.created_at)
            )
        ).scalars()
    )


async def _get(
    session: AsyncSession, access: WorkspaceAccess, key_id: uuid.UUID
) -> ModelCredential:
    row = (
        await session.execute(
            select(ModelCredential)
            .where(
                ModelCredential.workspace_id == access.workspace_id,
                ModelCredential.id == key_id,
                ModelCredential.deleted_at.is_(None),
            )
            .with_for_update()
        )
    ).scalar_one_or_none()
    if row is None:
        raise ModelKeyNotFoundError()
    return row


async def list_keys(
    session: AsyncSession, access: WorkspaceAccess, settings: Settings
) -> ModelKeysResponse:
    now = datetime.now(UTC)
    return ModelKeysResponse(
        storage_available=settings.model_keys_master_key is not None,
        providers=[ProviderOption(id=k, name=v) for k, v in keys.PROVIDERS.items()],
        jobs=[ProviderOption(id=k, name=v) for k, v in keys.JOBS.items()],
        keys=[to_response(row, now) for row in await _rows(session, access)],
    )


async def create_key(
    session: AsyncSession, access: WorkspaceAccess, settings: Settings, body: ModelKeyCreate
) -> ModelKeyResponse:
    master = _master(settings)
    existing = await _rows(session, access)
    if len(existing) >= MAX_KEYS:
        raise ModelKeyLimitError()
    secret = body.key.get_secret_value()
    row = ModelCredential(
        id=uuid.uuid4(),
        workspace_id=access.workspace_id,
        provider=body.provider,
        label=body.label.strip(),
        model=body.model,
        key_hint=keys.hint(secret),
        position=max((r.position for r in existing), default=-1) + 1,
        job=body.job,
        enabled=True,
        created_by_user_id=access.user_id,
    )
    row.encrypted_key = keys.encrypt(
        master,
        workspace_id=row.workspace_id,
        credential_id=row.id,
        provider=row.provider,
        key=secret,
    )
    session.add(row)
    await session.flush()
    await session.commit()
    return to_response(row, datetime.now(UTC))


async def update_key(
    session: AsyncSession,
    access: WorkspaceAccess,
    settings: Settings,
    key_id: uuid.UUID,
    body: ModelKeyUpdate,
) -> ModelKeyResponse:
    row = await _get(session, access, key_id)
    if body.label is not None:
        row.label = body.label.strip()
    if body.model is not None:
        if not keys.valid_model(row.provider, body.model):
            raise ModelKeyInvalidError()
        row.model = body.model
        row.cooldown_until, row.last_error_code = None, None
    if body.enabled is not None:
        row.enabled = body.enabled
    if body.job is not None:
        row.job = body.job or None
    if body.key is not None:
        secret = body.key.get_secret_value()
        row.encrypted_key = keys.encrypt(
            _master(settings),
            workspace_id=row.workspace_id,
            credential_id=row.id,
            provider=row.provider,
            key=secret,
        )
        row.key_hint = keys.hint(secret)
        row.cooldown_until, row.last_error_code = None, None
        row.test_status, row.test_error_code, row.tested_at = None, None, None
    row.updated_at = datetime.now(UTC)
    await session.commit()
    return to_response(row, datetime.now(UTC))


async def reorder_keys(
    session: AsyncSession, access: WorkspaceAccess, ids: list[uuid.UUID]
) -> list[ModelKeyResponse]:
    rows = await _rows(session, access)
    if sorted(ids) != sorted(r.id for r in rows) or len(set(ids)) != len(ids):
        raise ModelKeyOrderInvalidError()
    by_id = {r.id: r for r in rows}
    for position, key_id in enumerate(ids):
        by_id[key_id].position = position
    await session.commit()
    now = datetime.now(UTC)
    return [to_response(by_id[key_id], now) for key_id in ids]


async def delete_key(session: AsyncSession, access: WorkspaceAccess, key_id: uuid.UUID) -> None:
    row = await _get(session, access, key_id)
    row.encrypted_key = None
    row.enabled = False
    row.deleted_at = datetime.now(UTC)
    await session.commit()


async def request_test(
    session: AsyncSession, access: WorkspaceAccess, key_id: uuid.UUID
) -> ModelKeyResponse:
    """Queues a tiny real call with this key (a worker makes it; the API never calls models)."""
    row = await _get(session, access, key_id)
    row.test_status, row.test_error_code, row.tested_at = "PENDING", None, None
    outbox.enqueue(
        session,
        outbox.MODEL_KEY_TEST,
        workspace_id=row.workspace_id,
        payload={"workspace_id": str(row.workspace_id), "credential_id": str(row.id)},
    )
    await session.commit()
    return to_response(row, datetime.now(UTC))
