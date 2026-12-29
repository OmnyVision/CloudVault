import asyncio
import os
import secrets
from typing import TYPE_CHECKING, cast

import pytest

from app.entrypoints.rest.schemas import SecretEntriesResponse
from tests.conftest import validate_target

if TYPE_CHECKING:
    from httpx import AsyncClient, Response


def check(actual: object, expected: object) -> None:
    if actual != expected:
        pytest.fail("Unexpected result (payload redacted)")


def status(response: Response, code: int) -> None:
    if response.status_code != code:
        pytest.fail(f"Expected HTTP {code}, received {response.status_code}")


def bearer(response: Response) -> dict[str, str]:
    status(response, 200)
    return {"Authorization": "Bearer " + response.json()["access_token"]}


@pytest.mark.parametrize(
    "dsn",
    [
        "",
        "postgresql://127.0.0.1/prod",
        "postgresql://remote/cloudvault_test",
        "postgresql://127.0.0.1/cloudvault_test?host=remote",
    ],
)
def test_refuse_unsafe_target(dsn: str) -> None:
    with pytest.raises(ValueError, match="CLOUDVAULT_TEST_DSN"):
        validate_target(dsn)


async def test_health_and_parallel_init(client: AsyncClient) -> None:
    check(
        cast("object", (await client.get("/sys/health")).json()),
        {"initialized": False, "sealed": True, "status": "healthy"},
    )
    status(await client.get("/secret/list"), 503)
    status(await client.post("/sys/init"), 403)
    init = {"X-Init-Token": os.environ["APP_INIT_TOKEN"]}
    responses = await asyncio.gather(
        *(client.post("/sys/init", headers=init) for _ in range(4))
    )
    check(sorted(r.status_code for r in responses), [201, 400, 400, 400])
    status(await client.post("/sys/init", headers=init), 400)
    status(await client.get("/secret/list"), 401)
    status(await client.get("/secret/data/a"), 401)


async def test_approle_delete(root: AsyncClient) -> None:
    role = cast(
        "dict[str,str]",
        (await root.post("/sys/approle", json={"name": "worker"})).json(),
    )
    path = "/auth/approle/login"
    credentials = {key: role[key] for key in ("role_id", "secret_id")}
    token = bearer(await root.post(path, json=credentials))
    status(await root.get("/secret/list", headers=token), 200)
    status(await root.delete("/sys/approle/worker"), 204)
    status(await root.post(path, json=credentials), 401)
    status(await root.get("/secret/list", headers=token), 401)
    logs = await root.get("/sys/audit")
    entry = next(
        row
        for row in cast("list[dict[str,object]]", logs.json())
        if row["action"] == "approle_login"
    )
    check(entry["actor_name"], "worker")
    check(bool(entry["app_role_id"]), expected=True)
    check(role["secret_id"] in logs.text, expected=False)


async def test_user_revocation(root: AsyncClient) -> None:
    credentials = {"username": "operator", "password": secrets.token_urlsafe()}
    path = "/sys/users/operator"
    login = "/auth/login"
    status(await root.post(login, json=credentials), 401)
    status(await root.post("/sys/users", json={**credentials, "is_admin": True}), 201)
    status(
        await root.post(login, json={**credentials, "password": secrets.token_hex()}),
        401,
    )
    token = bearer(await root.post(login, json=credentials))
    status(await root.get("/sys/audit", headers=token), 200)
    status(await root.put(path, json={"is_admin": False}), 200)
    status(await root.get("/sys/audit", headers=token), 403)
    status(await root.put(path, json={"is_active": False}), 200)
    status(await root.get("/secret/list", headers=token), 401)
    status(await root.post(login, json=credentials), 401)
    status(await root.delete(path), 204)
    status(await root.post("/auth/logout"), 200)


async def test_named_policies(root: AsyncClient) -> None:
    rules = [
        {"path": "secret/data/team/*", "capabilities": ["read"]},
        {"path": "secret/metadata/team", "capabilities": ["list"]},
    ]
    policies = "/sys/policies"
    status(await root.post(policies, json={"name": "reader", "rules": rules}), 201)
    check(cast("object", (await root.get(policies)).json()[0]["name"]), "reader")
    role = cast(
        "dict[str,str]",
        (
            await root.post(
                "/sys/approle", json={"name": "reader", "policies": ["reader"]}
            )
        ).json(),
    )
    token = bearer(await root.post("/auth/approle/login", json=role))
    body = {"data": {"payload": secrets.token_hex()}}
    for name in ("team/one", "team2/private", "foreign/two"):
        status(await root.post("/secret/data/" + name, json=body), 201)
    path = "/secret/data/team/one"
    status(await root.get(path, headers=token), 200)
    status(await root.get("/secret/data/team/missing", headers=token), 404)
    status(await root.get("/secret/data/foreign/two", headers=token), 403)
    status(await root.post(path, headers=token, json=body), 403)
    status(await root.delete(path, headers=token), 403)
    status(await root.get("/secret/metadata/foreign", headers=token), 403)
    check(
        cast("object", (await root.get("/secret/metadata/team", headers=token)).json()),
        {"keys": ["one"]},
    )
    items = SecretEntriesResponse.model_validate_json(
        (await root.get("/secret/list", headers=token)).content
    ).items
    check([i.path for i in items], ["team/one"])
    status(await root.put(policies + "/reader", json={"rules": []}), 200)
    status(await root.get(path, headers=token), 403)
    status(await root.delete(policies + "/reader"), 204)
    check(
        body["data"]["payload"] in (await root.get("/sys/audit")).text, expected=False
    )


async def test_versions(root: AsyncClient) -> None:
    path = "/secret/data/item"
    values = [secrets.token_hex() for _ in range(8)]
    replies = await asyncio.gather(
        *(root.post(path, json={"data": {"v": v}}) for v in values)
    )
    check(sorted(r.json()["version"] for r in replies), list(range(1, len(values) + 1)))
    for value, reply in zip(values, replies, strict=True):
        version = cast("int", reply.json()["version"])
        check(
            cast(
                "object",
                (await root.get(path, params={"version": version})).json()["data"],
            ),
            {"v": value},
        )
    status(await root.delete(path), 204)
    status(await root.get(path), 404)
    status(await root.get(path + "?version=1"), 200)
    status(await root.post("/secret/undelete/item"), 200)
    status(await root.get(path), 200)
    check(
        len(
            cast(
                "list[object]",
                (await root.get("/secret/versions/item")).json()["versions"],
            )
        ),
        len(values),
    )


async def test_expiry(root: AsyncClient) -> None:
    role = cast(
        "dict[str,str]",
        (
            await root.post("/sys/approle", json={"name": "short", "token_ttl": 1})
        ).json(),
    )
    token = bearer(await root.post("/auth/approle/login", json=role))
    path = "/secret/data/a/b"
    status(await root.post(path, json={"data": {}, "ttl": 1}), 201)
    await asyncio.sleep(1.1)
    status(await root.get("/secret/list", headers=token), 401)
    status(await root.get(path), 404)
    check(cast("object", (await root.get("/secret/metadata/a")).json()["keys"]), [])
    check(cast("object", (await root.get("/secret/list")).json()["items"]), [])


async def test_errors(root: AsyncClient) -> None:
    value = secrets.token_hex(50)
    response = await root.post("/auth/login", json={"username": "u", "password": value})
    status(response, 422)
    check(value in response.text, expected=False)
    status(await root.post("/secret/data/item", json={"ttl": 0, "data": {}}), 422)
    for code in (201, 409):
        status(await root.post("/sys/approle", json={"name": "dup"}), code)
    status(await root.get("/sys/approle"), 200)
