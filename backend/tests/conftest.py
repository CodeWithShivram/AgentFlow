import asyncio
import json
import os
import socket
from typing import Any

# Tests never call a real model provider, whatever the developer's .env configures (ADR-0020):
# real environment variables take precedence over .env, so these force the mock provider for
# every Settings() built in this test session, including in-process workers.
os.environ["MODEL_PROVIDER"] = "mock"
os.environ["MODEL_NAME"] = "mock-1"
os.environ["MODEL_API_KEY"] = ""  # overrides any real key in .env
os.environ.pop("MODEL_API_BASE", None)

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic_settings import BaseSettings, PydanticBaseSettingsSource

from app.core.config import Settings

# Async psycopg needs a selector event loop on Windows (ADR-0005).
LOOP_FACTORY = asyncio.SelectorEventLoop

UNIT_PG_PASSWORD = "unit-test-pg-secret"
UNIT_REDIS_PASSWORD = "unit-test-redis-secret"
UNIT_API_DB_PASSWORD = "unit-test-api-db-secret"
UNIT_JWT_KEY_ID = "test-k1"
UNIT_JWT_KEY = "unit-test-jwt-signing-key-0123456789abcdef"
# The frontend origin a browser would send; unsafe requests without an allowed Origin are rejected.
ALLOWED_ORIGIN = "http://localhost:3000"


@pytest.fixture
def anyio_backend() -> tuple[str, dict[str, Any]]:
    return ("asyncio", {"loop_factory": LOOP_FACTORY})


def closed_port() -> int:
    """A localhost port with nothing listening on it."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        port: int = sock.getsockname()[1]
    return port


class _IsolatedSettings(Settings):
    """Settings built only from constructor arguments: no .env file and no environment
    variables. CI and developer shells export real settings (e.g. WORKER_DB_PASSWORD), which
    must not leak into unit tests."""

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        return (init_settings,)


# A fixed test master key for workspace model keys (ADR-0082): 32 bytes, URL-safe base64.
TEST_MODEL_KEYS_MASTER = "dGVzdC1tYXN0ZXIta2V5LWZvci1hZ2VudGZsb3ctMDE="


def make_settings(**overrides: Any) -> Settings:
    """Isolated settings: ignores .env and the environment, and points at ports where nothing
    listens."""
    values: dict[str, Any] = {
        "app_env": "test",
        "autopilot_poll_seconds": 0,  # tests drive autopilot.tick themselves (ADR-0077)
        "postgres_user": "agentflow",
        "postgres_password": UNIT_PG_PASSWORD,
        "postgres_db": "agentflow",
        "api_db_password": UNIT_API_DB_PASSWORD,
        "postgres_port": closed_port(),
        "redis_password": UNIT_REDIS_PASSWORD,
        "redis_port": closed_port(),
        "health_check_timeout_seconds": 1.0,
        "redis_socket_timeout_seconds": 1.0,
        "db_connect_timeout_seconds": 1,
        "auth_jwt_signing_keys": {UNIT_JWT_KEY_ID: UNIT_JWT_KEY},
        "auth_jwt_active_key_id": UNIT_JWT_KEY_ID,
        "cors_allowed_origins": [ALLOWED_ORIGIN],
    }
    values.update(overrides)
    return _IsolatedSettings(**values)


def make_client(app: FastAPI, *, raise_server_exceptions: bool = True) -> TestClient:
    return TestClient(
        app,
        raise_server_exceptions=raise_server_exceptions,
        backend_options={"loop_factory": LOOP_FACTORY},
        headers={"Origin": ALLOWED_ORIGIN},
    )


def json_log_lines(output: str) -> list[dict[str, Any]]:
    lines: list[dict[str, Any]] = []
    for line in output.splitlines():
        if line.startswith("{"):
            lines.append(json.loads(line))
    return lines
