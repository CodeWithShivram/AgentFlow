"""Workspace model key API models (ADR-0082). Keys go in, never out: responses carry a hint."""

import uuid
from datetime import datetime
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, SecretStr, model_validator

from app.llm import keys

Label = Field(min_length=1, max_length=100)
Model = Field(min_length=3, max_length=200)
Key = Field(min_length=8, max_length=500)


def _check_job(job: str | None) -> None:
    if job is not None and job not in keys.JOBS:
        raise ValueError(f"job must be one of: {', '.join(keys.JOBS)}")


def _check_key(value: SecretStr | None) -> None:
    if value is not None and any(c.isspace() for c in value.get_secret_value()):
        raise ValueError("the key must not contain spaces or line breaks")


class ModelKeyCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider: str
    label: str = Label
    model: str = Model
    key: SecretStr = Key
    # The job this key serves (ADR-0083); None = every job.
    job: str | None = None

    @model_validator(mode="after")
    def _valid(self) -> Self:
        _check_job(self.job)
        if self.provider not in keys.PROVIDERS:
            raise ValueError(f"provider must be one of: {', '.join(keys.PROVIDERS)}")
        if not keys.valid_model(self.provider, self.model):
            raise ValueError(f"model must be a {self.provider}/<model> name")
        _check_key(self.key)
        return self


class ModelKeyUpdate(BaseModel):
    """Changes to a key: any of label, model, enabled, or a replacement key."""

    model_config = ConfigDict(extra="forbid")

    label: str | None = Field(default=None, min_length=1, max_length=100)
    model: str | None = Field(default=None, min_length=3, max_length=200)
    enabled: bool | None = None
    key: SecretStr | None = Field(default=None, min_length=8, max_length=500)
    # "" = every job; a job name = only that job (ADR-0083).
    job: str | None = None

    @model_validator(mode="after")
    def _valid(self) -> Self:
        _check_key(self.key)
        _check_job(self.job or None)
        return self


class ModelKeyOrder(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ids: list[uuid.UUID] = Field(min_length=1, max_length=50)


class ModelKeyResponse(BaseModel):
    id: uuid.UUID
    provider: str
    label: str
    model: str
    key_hint: str
    position: int
    job: str | None
    enabled: bool
    resting_until: datetime | None
    last_error_code: str | None
    last_used_at: datetime | None
    test_status: str | None
    test_error_code: str | None
    tested_at: datetime | None
    created_at: datetime


class ProviderOption(BaseModel):
    id: str
    name: str


class ModelKeysResponse(BaseModel):
    # False when MODEL_KEYS_MASTER_KEY is not configured: keys cannot be added.
    storage_available: bool
    providers: list[ProviderOption]
    jobs: list[ProviderOption]
    keys: list[ModelKeyResponse]
