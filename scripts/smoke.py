"""Exercise the unpacked Compose distribution without printing credentials."""

import os
import secrets
import sys
from pathlib import Path

import httpx


def smoke(api: httpx.Client, state: Path) -> None:
    health = api.get("/sys/health").raise_for_status().json()
    if not state.exists():
        if health["initialized"]:
            msg = "Expected a fresh volume"
            raise RuntimeError(msg)
        init = api.post(
            "/sys/init", headers={"X-Init-Token": os.environ["APP_INIT_TOKEN"]}
        )
        payload = init.raise_for_status().json()
        value = secrets.token_hex()
        api.headers["Authorization"] = "Bearer " + payload["root_token"]
        api.post("/secret/data/demo", json={"data": {"v": value}}).raise_for_status()
        state.write_text("\n".join([payload["keys"][0], payload["root_token"], value]))
        return
    if not health["sealed"] or not health["initialized"]:
        msg = "Unexpected state after restart"
        raise RuntimeError(msg)
    key, token, value = state.read_text().splitlines()
    api.post("/sys/unseal", json={"key": key}).raise_for_status()
    api.headers["Authorization"] = "Bearer " + token
    if api.get("/secret/data/demo").raise_for_status().json()["data"] != {"v": value}:
        msg = "Round-trip failed"
        raise RuntimeError(msg)
    state.unlink()


if __name__ == "__main__":
    with httpx.Client(base_url="http://" + sys.argv[1], trust_env=False) as client:
        smoke(client, Path(sys.argv[2]))
