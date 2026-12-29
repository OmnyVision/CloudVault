import asyncio
import os
import secrets
import socket
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from typing import TYPE_CHECKING

import asyncpg
import pytest
from alembic import command
from alembic.config import Config
from httpx import AsyncClient, TransportError

from tests.test_api import check, status

if TYPE_CHECKING:
    from collections.abc import AsyncIterator


@asynccontextmanager
async def server() -> AsyncIterator[AsyncClient]:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        "uvicorn",
        "app.main:app",
        "--no-access-log",
        "--port",
        str(port),
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        async with AsyncClient(
            base_url=f"http://127.0.0.1:{port}", trust_env=False
        ) as api:
            async with asyncio.timeout(25):
                while process.returncode is None:
                    try:
                        await api.get("/sys/health")
                    except TransportError:
                        await asyncio.sleep(0.1)
                    else:
                        break
                else:
                    pytest.fail("API startup failed")
            yield api
    finally:
        if process.returncode is None:
            process.terminate()
        async with asyncio.timeout(10):
            _, logs = await process.communicate()
        check(b"private-path" in logs, expected=False)


async def test_restart(migrated: str) -> None:
    check(migrated, os.environ["APP_PG_DSN"])
    path = "/secret/data/private-path"
    value = secrets.token_urlsafe()
    async with server() as api:
        init = await api.post(
            "/sys/init", headers={"X-Init-Token": os.environ["APP_INIT_TOKEN"]}
        )
        status(init, 201)
        key = init.json()["keys"][0]
        headers = {"Authorization": "Bearer " + init.json()["root_token"]}
        status(await api.post(path, json={"data": {"v": value}}, headers=headers), 201)
    async with server() as api:
        check(
            (await api.get("/sys/health")).json(),
            {"initialized": True, "sealed": True, "status": "healthy"},
        )
        status(await api.get(path, headers=headers), 503)
        status(await api.post("/sys/unseal", json={"key": secrets.token_hex()}), 400)
        status(await api.get(path, headers=headers), 503)
        status(await api.post("/sys/unseal", json={"key": key}), 200)
        check((await api.get(path, headers=headers)).json()["data"], {"v": value})
        status(await api.post("/sys/seal", headers=headers), 200)
        status(await api.get(path, headers=headers), 503)


async def test_outage(migrated: str) -> None:
    name = migrated.rsplit("/", 1)[1]
    admin = await asyncpg.connect(os.environ["CLOUDVAULT_TEST_DSN"])
    try:
        await admin.execute("ALTER DATABASE " + name + " ALLOW_CONNECTIONS false")
        async with server() as api:
            status(await api.get("/sys/health"), 503)
            await admin.execute("ALTER DATABASE " + name + " ALLOW_CONNECTIONS true")
            status(await api.get("/sys/health"), 200)
            await admin.execute("ALTER DATABASE " + name + " ALLOW_CONNECTIONS false")
            await admin.execute(
                "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                "WHERE datname=$1",
                name,
            )
            status(await api.get("/sys/health"), 503)
            await admin.execute("ALTER DATABASE " + name + " ALLOW_CONNECTIONS true")
            status(await api.get("/sys/health"), 200)
    finally:
        await admin.close()


async def test_upgrade(database: str) -> None:
    config = Config("alembic.ini")
    before = "d3f5a7b9c1e2"
    await asyncio.to_thread(command.upgrade, config, before)
    dsn = database.replace("postgresql+asyncpg", "postgresql")
    db = await asyncpg.connect(dsn)
    try:
        await db.execute(
            "INSERT INTO app_roles(name,role_id,secret_id_hash)"
            " VALUES ('legacy','sample',$1)",
            secrets.token_hex(32),
        )
        await db.execute(
            "INSERT INTO audit_logs(action,app_role_id) "
            "SELECT 'login',id FROM app_roles"
        )
        await db.execute(
            "INSERT INTO users(username,password_hash) VALUES ('old',$1)",
            secrets.token_hex(),
        )
        await db.execute(
            "INSERT INTO audit_logs(action,user_id) SELECT 'login',id FROM users"
        )
        await asyncio.to_thread(command.upgrade, config, "head")
        check(
            await db.fetchval(
                "SELECT count(*) FROM audit_logs WHERE actor_name IN ('legacy','old')"
            ),
            len(("old", "legacy")),
        )
        await asyncio.to_thread(command.downgrade, config, before)
        await asyncio.to_thread(command.upgrade, config, "head")
        await db.execute("DELETE FROM app_roles; DELETE FROM users")
        check(
            await db.fetchval(
                "SELECT actor_name FROM audit_logs WHERE app_role_id IS NOT NULL"
            ),
            "legacy",
        )
        check(
            await db.fetchval(
                "SELECT actor_name FROM audit_logs WHERE user_id IS NOT NULL"
            ),
            "old",
        )
    finally:
        await db.close()


async def cli(*args: str) -> tuple[int, bytes]:
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith("_proxy")}
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        "app.cli.main",
        *args,
        env=env,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,
    )
    output, _ = await process.communicate()
    return await process.wait(), output


async def test_cli(migrated: str) -> None:
    check(migrated, os.environ["APP_PG_DSN"])
    async with server() as api:
        args = ("--addr", str(api.base_url))
        code, _ = await cli(*args, "init")
        check(code, 0)
        config = Path.home() / ".cloudvault" / "config.json"
        check(config.stat().st_mode & 0o777, 0o600)
        check(config.parent.stat().st_mode & 0o777, 0o700)
        code, _ = await cli(*args, "secret", "write", "item", '{"n":1}')
        check(code, 0)
        code, out = await cli(*args, "secret", "read", "missing")
        check(code, 1)
        check(b"HTTP 404" in out, expected=True)
        check(b"Traceback" in out, expected=False)
