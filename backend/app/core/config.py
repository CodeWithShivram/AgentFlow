"""Centralized application settings, loaded from the environment and the repo-root .env."""

import base64
import binascii
import re
from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import quote

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL
from starlette.requests import HTTPConnection

REPO_ROOT_ENV_FILE = Path(__file__).resolve().parents[3] / ".env"

# Values that must never be used as real secrets in production.
_PLACEHOLDER_SECRETS = frozenset({"change-me", "changeme", "password", "secret"})
# Shorter secrets are not redacted by value, to avoid mangling ordinary log text.
_MIN_REDACTABLE_SECRET_LENGTH = 6
# HS256 keys must carry at least 256 bits; 32 characters is the floor, 64 is recommended.
_MIN_JWT_KEY_LENGTH = 32
# An origin is scheme://host[:port] with no path, query or wildcard.
_ORIGIN = re.compile(r"https?://[A-Za-z0-9.-]+(:[0-9]{1,5})?")

Environment = Literal["development", "test", "production"]
LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=REPO_ROOT_ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: Environment = "development"
    service_name: str = Field(default="agentflow-api", min_length=1)
    log_level: LogLevel = "INFO"

    postgres_host: str = "127.0.0.1"
    postgres_port: int = Field(default=5432, ge=1, le=65535)
    postgres_user: str = Field(min_length=1)
    postgres_password: SecretStr = Field(min_length=1)
    postgres_db: str = Field(min_length=1)
    db_pool_size: int = Field(default=5, ge=1, le=100)
    db_max_overflow: int = Field(default=5, ge=0, le=100)
    db_pool_timeout_seconds: float = Field(default=5.0, gt=0, le=60)
    db_connect_timeout_seconds: int = Field(default=5, ge=1, le=60)

    redis_host: str = "127.0.0.1"
    redis_port: int = Field(default=6379, ge=1, le=65535)
    redis_password: SecretStr = Field(min_length=1)
    redis_db: int = Field(default=0, ge=0, le=15)
    redis_socket_timeout_seconds: float = Field(default=2.0, gt=0, le=60)

    health_check_timeout_seconds: float = Field(default=2.0, gt=0, le=30)
    # How long an idempotency key is remembered (default 24 h, max 30 days).
    idempotency_key_ttl_seconds: int = Field(default=86_400, ge=60, le=2_592_000)
    # How long an agent's approval request waits for an admin before it expires and counts as
    # a rejection (ADR-0037; default 24 h, max 30 days).
    intervention_approval_ttl_hours: int = Field(default=24, ge=1, le=720)

    # --- Artifact storage (ADR-0047) ---
    # Where stored artifacts live: a local folder outside the repository, created on first use.
    artifact_storage_root: Path = Field(
        default_factory=lambda: Path.home() / ".agentflow" / "artifacts"
    )
    # The largest artifact stored, in bytes (default 200 MiB, at most 2 GiB).
    artifact_max_bytes: int = Field(default=200 * 1024 * 1024, ge=1024, le=2 * 1024 * 1024 * 1024)
    # Project workspaces (ADR-0049): one platform-written Git repository per software project.
    project_workspace_root: Path = Field(
        default_factory=lambda: Path.home() / ".agentflow" / "workspaces"
    )

    # --- Authentication (ADR-0007) ---
    # Key ring as JSON: {"<key id>": "<secret>"}. Tokens are signed with the active key and
    # verified with any key in the ring, so keys can be rotated without logging users out.
    auth_jwt_signing_keys: dict[str, SecretStr]
    auth_jwt_active_key_id: str = Field(min_length=1, max_length=64)
    auth_jwt_issuer: str = Field(default="agentflow-api", min_length=1)
    auth_jwt_audience: str = Field(default="agentflow", min_length=1)
    auth_access_token_ttl_seconds: int = Field(default=900, ge=60, le=900)
    auth_refresh_token_ttl_seconds: int = Field(default=604_800, ge=300, le=2_592_000)
    auth_session_max_age_seconds: int = Field(default=2_592_000, ge=300, le=7_776_000)
    # None = secure cookies in production only. Production rejects False.
    auth_cookie_secure: bool | None = None
    auth_login_attempts_per_minute: int = Field(default=10, ge=1, le=1_000)
    auth_requests_per_minute: int = Field(default=60, ge=1, le=10_000)
    workspace_invitation_ttl_seconds: int = Field(default=604_800, ge=300, le=2_592_000)
    # --- Database roles (ADR-0012, OD-13) ---
    # The API connects as a restricted role that row-level security applies to. POSTGRES_USER
    # is the administrator and schema owner: migrations, seeding and role provisioning only.
    api_db_user: str = Field(default="agentflow_api", min_length=1, max_length=63)
    api_db_password: SecretStr | None = None
    # --- Model gateway (ADR-0013, ADR-0020) ---
    # "mock" (default: deterministic, no keys) or "litellm" (real providers). With litellm,
    # MODEL_NAME is a LiteLLM model string such as "anthropic/<model>", and every profile uses it.
    model_provider: Literal["mock", "litellm"] = "mock"
    model_name: str = Field(default="mock-1", min_length=1, max_length=200)
    model_api_key: SecretStr | None = None
    # Optional endpoint, e.g. a local Ollama server or a provider-compatible proxy.
    model_api_base: str | None = Field(
        default=None, max_length=500, pattern=r"^https?://[A-Za-z0-9.-]+(:[0-9]{1,5})?(/\S*)?$"
    )
    model_timeout_seconds: float = Field(default=60.0, gt=0, le=600)
    # Transient provider errors (overloaded, rate limited, timeout; ADR-0066): retries of the same
    # model after a short backoff, then the optional fallback model (a LiteLLM model string).
    model_transient_retries: int = Field(default=1, ge=0, le=3)
    model_fallback_name: str | None = Field(default=None, min_length=1, max_length=200)
    # Per-job models for the platform key (ADR-0083), as JSON, e.g.
    # {"planning": "gemini/gemini-3.5-pro"}. Jobs: planning, building, fixing, reviewing; others
    # use MODEL_NAME. They share MODEL_API_KEY, so they must be MODEL_NAME's provider.
    model_job_models: dict[str, str] = Field(default_factory=dict)
    # Workspace model keys (ADR-0082): the master key that encrypts them at rest, 32 random bytes
    # as URL-safe base64 (`python -m app.llm.keys new-master-key` prints one). Without it,
    # workspaces cannot store keys and every call uses MODEL_API_KEY as before.
    model_keys_master_key: SecretStr | None = None
    # Server-side "Build it for me" (ADR-0077): seconds between the API's autopilot passes;
    # 0 turns the loop off (tests drive `autopilot.tick` themselves).
    autopilot_poll_seconds: float = Field(default=3.0, ge=0, le=60)
    # --- Background execution (ADR-0010) ---
    # Celery broker: the same Redis server, separate logical database from rate limiting.
    celery_broker_redis_db: int = Field(default=1, ge=0, le=15)
    # Workers connect as a restricted, non-superuser role (see app/db/roles.py).
    worker_db_user: str = Field(default="agentflow_worker", min_length=1, max_length=63)
    worker_db_password: SecretStr | None = None
    outbox_lease_seconds: int = Field(default=60, ge=5, le=3600)
    outbox_max_attempts: int = Field(default=10, ge=1, le=100)
    outbox_batch_size: int = Field(default=100, ge=1, le=1000)
    cleanup_batch_size: int = Field(default=500, ge=1, le=10_000)
    cleanup_max_batches: int = Field(default=20, ge=1, le=1000)

    # Browser origins allowed to make credentialed requests (CORS) and unsafe requests.
    cors_allowed_origins: list[str] = Field(
        default=["http://localhost:3000", "http://127.0.0.1:3000"], min_length=1
    )

    @model_validator(mode="after")
    def _validate_auth(self) -> "Settings":
        if self.auth_jwt_active_key_id not in self.auth_jwt_signing_keys:
            raise ValueError("AUTH_JWT_ACTIVE_KEY_ID must name a key in AUTH_JWT_SIGNING_KEYS")
        short = [
            kid
            for kid, key in self.auth_jwt_signing_keys.items()
            if len(key.get_secret_value()) < _MIN_JWT_KEY_LENGTH
        ]
        if short:
            raise ValueError(
                f"AUTH_JWT_SIGNING_KEYS entries must be at least {_MIN_JWT_KEY_LENGTH} "
                f"characters (too short: {', '.join(short)})"
            )
        for origin in self.cors_allowed_origins:
            if not _ORIGIN.fullmatch(origin):
                raise ValueError(f"CORS_ALLOWED_ORIGINS entry is not a plain origin: {origin!r}")
        if self.auth_refresh_token_ttl_seconds > self.auth_session_max_age_seconds:
            raise ValueError("AUTH_REFRESH_TOKEN_TTL_SECONDS cannot exceed the session max age")
        if (
            self.model_provider == "litellm"
            and self.model_api_key is None
            and self.model_api_base is None
        ):
            raise ValueError("MODEL_API_KEY is required for litellm unless MODEL_API_BASE is set")
        unknown_jobs = set(self.model_job_models) - {"planning", "building", "fixing", "reviewing"}
        if unknown_jobs:
            raise ValueError(
                f"MODEL_JOB_MODELS has unknown jobs: {', '.join(sorted(unknown_jobs))}"
            )
        provider = self.model_name.split("/", 1)[0] if "/" in self.model_name else None
        for job, name in self.model_job_models.items():
            if not name or len(name) > 200:
                raise ValueError(f"MODEL_JOB_MODELS[{job}] must be a model name")
            if provider is not None and not name.startswith(f"{provider}/"):
                raise ValueError(
                    f"MODEL_JOB_MODELS[{job}] must be a {provider}/ model: it uses MODEL_API_KEY "
                    "(use workspace keys for other providers)"
                )
        if self.model_keys_master_key is not None:
            try:
                raw = base64.urlsafe_b64decode(self.model_keys_master_key.get_secret_value())
            except (ValueError, binascii.Error):
                raw = b""
            if len(raw) != 32:
                raise ValueError("MODEL_KEYS_MASTER_KEY must be 32 bytes as URL-safe base64")
        if self.is_production:
            if self.auth_cookie_secure is False:
                raise ValueError("AUTH_COOKIE_SECURE cannot be false in production")
            insecure = [o for o in self.cors_allowed_origins if not o.startswith("https://")]
            if insecure:
                raise ValueError(f"production CORS origins must use https: {', '.join(insecure)}")
        return self

    @model_validator(mode="after")
    def _validate_artifact_root(self) -> "Settings":
        # Artifacts and generated projects are never inside the source tree (handoff section 3).
        for name, root in (
            ("ARTIFACT_STORAGE_ROOT", self.artifact_storage_root),
            ("PROJECT_WORKSPACE_ROOT", self.project_workspace_root),
        ):
            if not root.is_absolute():
                raise ValueError(f"{name} must be an absolute path")
            if root.resolve().is_relative_to(REPO_ROOT_ENV_FILE.parent.resolve()):
                raise ValueError(f"{name} must be outside the repository")
        return self

    @model_validator(mode="after")
    def _reject_placeholder_secrets_in_production(self) -> "Settings":
        if self.app_env != "production":
            return self
        secrets: list[tuple[str, SecretStr]] = [
            ("POSTGRES_PASSWORD", self.postgres_password),
            ("REDIS_PASSWORD", self.redis_password),
        ]
        if self.worker_db_password is not None:
            secrets.append(("WORKER_DB_PASSWORD", self.worker_db_password))
        if self.api_db_password is not None:
            secrets.append(("API_DB_PASSWORD", self.api_db_password))
        if self.model_api_key is not None:
            secrets.append(("MODEL_API_KEY", self.model_api_key))
        if self.model_keys_master_key is not None:
            secrets.append(("MODEL_KEYS_MASTER_KEY", self.model_keys_master_key))
        weak = [
            name
            for name, secret in secrets
            if secret.get_secret_value().strip().lower() in _PLACEHOLDER_SECRETS
        ]
        if any(
            key.get_secret_value().lower().startswith("change-me")
            for key in self.auth_jwt_signing_keys.values()
        ):
            weak.append("AUTH_JWT_SIGNING_KEYS")
        if weak:
            raise ValueError(f"{', '.join(weak)} must be set to a real secret in production")
        return self

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def api_docs_enabled(self) -> bool:
        return not self.is_production

    @property
    def cookies_secure(self) -> bool:
        return self.is_production if self.auth_cookie_secure is None else self.auth_cookie_secure

    @property
    def database_url(self) -> URL:
        """The administrator and schema owner (POSTGRES_USER): migrations, seeding, provisioning.

        psycopg 3; create_async_engine selects its async dialect. str(URL) masks the password.
        """
        return URL.create(
            "postgresql+psycopg",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )

    @property
    def api_database_url(self) -> URL:
        """The restricted API role; row-level security applies to it (ADR-0012)."""
        if self.api_db_password is None:
            raise ValueError("API_DB_PASSWORD must be set to run the API")
        return URL.create(
            "postgresql+psycopg",
            username=self.api_db_user,
            password=self.api_db_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )

    @property
    def worker_database_url(self) -> URL:
        """psycopg 3 sync URL for Celery workers, using the restricted worker role."""
        if self.worker_db_password is None:
            raise ValueError("WORKER_DB_PASSWORD must be set to run workers")
        return URL.create(
            "postgresql+psycopg",
            username=self.worker_db_user,
            password=self.worker_db_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )

    @property
    def celery_broker_url(self) -> str:
        password = quote(self.redis_password.get_secret_value(), safe="")
        return (
            f"redis://:{password}@{self.redis_host}:{self.redis_port}/{self.celery_broker_redis_db}"
        )

    def secret_values(self) -> list[str]:
        """Secret values to redact from logs."""
        values = [
            self.postgres_password.get_secret_value(),
            self.redis_password.get_secret_value(),
            *(key.get_secret_value() for key in self.auth_jwt_signing_keys.values()),
            *([self.worker_db_password.get_secret_value()] if self.worker_db_password else []),
            *([self.api_db_password.get_secret_value()] if self.api_db_password else []),
            *([self.model_api_key.get_secret_value()] if self.model_api_key else []),
            *(
                [self.model_keys_master_key.get_secret_value()]
                if self.model_keys_master_key
                else []
            ),
        ]
        return [v for v in values if len(v) >= _MIN_REDACTABLE_SECRET_LENGTH]


@lru_cache
def get_settings() -> Settings:
    return Settings()  # required fields come from the environment


def get_app_settings(connection: HTTPConnection) -> Settings:
    settings: Settings = connection.app.state.settings
    return settings
