import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from pydantic import TypeAdapter, ValidationError

CONFIG_DIR = Path.home() / ".cloudvault"
CONFIG_FILE = CONFIG_DIR / "config.json"


def load() -> dict[str, str]:
    """Load the local config file (if any)."""
    if CONFIG_FILE.exists():
        try:
            return TypeAdapter(dict[str, str]).validate_json(CONFIG_FILE.read_bytes())
        except ValidationError, OSError:
            return {}
    return {}


def save(data: dict[str, str]) -> None:
    """Persist the local config file with restrictive permissions."""
    CONFIG_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
    CONFIG_DIR.chmod(0o700)
    with NamedTemporaryFile(dir=CONFIG_DIR, mode="w", delete_on_close=False) as tmp:
        json.dump(data, tmp, indent=2)
        tmp.close()
        _ = Path(tmp.name).replace(CONFIG_FILE)


def get_addr() -> str:
    """Return the server address (env > config > default)."""
    return (
        os.environ.get("CLOUDVAULT_ADDR")
        or load().get("addr")
        or "http://localhost:8000"
    )


def get_token() -> str | None:
    """Return the stored token (env > config)."""
    return os.environ.get("CLOUDVAULT_TOKEN") or load().get("token")


def set_token(token: str) -> None:
    """Store the auth token locally."""
    data = load()
    data["token"] = token
    save(data)


def clear_token() -> None:
    """Remove the stored auth token."""
    data = load()
    _ = data.pop("token", None)
    save(data)
