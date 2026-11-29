"""Workspace model keys (Step 9.38, ADR-0082): admins add, label, order, enable, test, replace
and delete the keys the workspace's model calls use. Keys are never returned."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from app.api.deps import DbSession, SettingsDep, workspace_role
from app.models import WorkspaceRole
from app.schemas.model_keys import (
    ModelKeyCreate,
    ModelKeyOrder,
    ModelKeyResponse,
    ModelKeysResponse,
    ModelKeyUpdate,
)
from app.services import model_keys as service
from app.services.authorization import WorkspaceAccess

router = APIRouter(prefix="/workspaces/{workspace_id}/model-keys", tags=["model keys"])

Admin = Annotated[WorkspaceAccess, Depends(workspace_role(WorkspaceRole.ADMIN))]


@router.get("")
async def list_keys(access: Admin, session: DbSession, settings: SettingsDep) -> ModelKeysResponse:
    """The workspace's keys in the order calls try them, with hints only."""
    return await service.list_keys(session, access, settings)


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_key(
    body: ModelKeyCreate, access: Admin, session: DbSession, settings: SettingsDep
) -> ModelKeyResponse:
    """Adds a key at the end of the order. The key is encrypted at once and never shown again."""
    return await service.create_key(session, access, settings, body)


@router.post("/order")
async def reorder_keys(
    body: ModelKeyOrder, access: Admin, session: DbSession
) -> list[ModelKeyResponse]:
    """Sets the order calls try the keys in: every key of the workspace, once."""
    return await service.reorder_keys(session, access, body.ids)


@router.patch("/{key_id}")
async def update_key(
    key_id: uuid.UUID,
    body: ModelKeyUpdate,
    access: Admin,
    session: DbSession,
    settings: SettingsDep,
) -> ModelKeyResponse:
    """Renames, changes the model, enables or disables, or replaces the key."""
    return await service.update_key(session, access, settings, key_id, body)


@router.post("/{key_id}/test", status_code=status.HTTP_202_ACCEPTED)
async def test_key(key_id: uuid.UUID, access: Admin, session: DbSession) -> ModelKeyResponse:
    """Queues one tiny real call with this key; the result appears on the key."""
    return await service.request_test(session, access, key_id)


@router.delete("/{key_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_key(key_id: uuid.UUID, access: Admin, session: DbSession) -> Response:
    """Deletes the key (its encrypted value is wiped; usage history still names it)."""
    await service.delete_key(session, access, key_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
