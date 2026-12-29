import asyncio
import os
import secrets
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

import asyncpg
import pytest
from alembic import command
from alembic.config import Config
from httpx import ASGITransport, AsyncClient
from pydantic import PostgresDsn

from app.business_logic.seal import seal_state
from app.config.config import database_config
from app.entrypoints.rest.app import create_app
from app.entrypoints.rest.rate_limit import login_limiter, unseal_limiter
from app.repositories.database import database_client

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from pathlib import Path


def validate_target(dsn: str) -> None:
    url = urlsplit(dsn)
    if (
        url.scheme != "postgresql"
        or url.hostname != "127.0.0.1"
        or url.path != "/cloudvault_test"
        or url.query
        or url.fragment
    ):
        msg = "Use CLOUDVAULT_TEST_DSN with a disposable local cloudvault_test database"
        raise ValueError(msg)


@pytest.fixture
async def database(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> AsyncIterator[str]:
    dsn = os.environ.get("CLOUDVAULT_TEST_DSN", "")
    validate_target(dsn)
    admin = await asyncpg.connect(dsn)
    name = "cv_test_" + secrets.token_hex(12)
    target = (
        dsn.rsplit("/", 1)[0].replace("postgresql:", "postgresql+asyncpg:") + "/" + name
    )
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("APP_PG_DSN", target)
    try:
        _ = await admin.execute("CREATE DATABASE " + name)
        try:
            yield target
        finally:
            _ = await admin.execute("DROP DATABASE " + name + " WITH (FORCE)")
    finally:
        await admin.close()


@pytest.fixture
async def migrated(database: str) -> str:
    await asyncio.to_thread(command.upgrade, Config("alembic.ini"), "head")
    return database


@pytest.fixture
async def client(
    migrated: str, monkeypatch: pytest.MonkeyPatch
) -> AsyncIterator[AsyncClient]:
    monkeypatch.setattr(database_config, "PG_DSN", PostgresDsn(migrated))
    seal_state.reset()
    login_limiter.reset()
    unseal_limiter.reset()
    try:
        async with AsyncClient(
            transport=ASGITransport(app=create_app()),
            base_url="http://test",
            trust_env=False,
        ) as http:
            yield http
    finally:
        await database_client.close()
        seal_state.reset()


@pytest.fixture
async def root(client: AsyncClient) -> AsyncClient:
    response = await client.post(
        "/sys/init", headers={"X-Init-Token": os.environ["APP_INIT_TOKEN"]}
    )
    _ = response.raise_for_status()
    client.headers["Authorization"] = "Bearer " + response.json()["root_token"]
    return client
