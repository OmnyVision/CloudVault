import json
import os
from pathlib import Path

CONFIG_DIR = Path.home() / ".cloudvault"
CONFIG_FILE = CONFIG_DIR / "config.json"


def load() -> dict:
    """Load the local config file (if any)."""
    if CONFIG_FILE.exists():
        try:
            return json.loads(CONFIG_FILE.read_text())
        except json.JSONDecodeError, OSError:
            return {}
    return {}


def save(data: dict) -> None:
    """Persist the local config file with restrictive permissions."""
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE.write_text(json.dumps(data, indent=2))
    try:
        CONFIG_FILE.chmod(0o600)
    except OSError:
        pass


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
    data.pop("token", None)
    save(data)
