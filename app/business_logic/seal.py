import hashlib
import secrets
from typing import TYPE_CHECKING

from cryptography.fernet import Fernet

from app.config.config import app_config

if TYPE_CHECKING:
    from app.repositories.system_state import SystemStateRepository


def hash_sha256(value: str | bytes) -> str:
    """Return the SHA-256 hex digest of a string or bytes value."""
    if isinstance(value, str):
        value = value.encode()
    return hashlib.sha256(value).hexdigest()


class SealState:
    """In-memory seal state (master key is never persisted)."""

    def __init__(self) -> None:
        """Start sealed without key material."""
        self.reset()

    def reset(self) -> None:
        """Start sealed without key material."""
        self.loaded: bool = False
        self.initialized: bool = False
        self.sealed: bool = True
        self.master_key: bytes | None = None
        self.master_key_hash: str | None = None
        self.root_token_hash: str | None = None


seal_state = SealState()


class SealService:
    """Manage init/unseal/seal lifecycle and the in-memory master key."""

    def __init__(self, system_state_repo: SystemStateRepository) -> None:
        """Bind service dependencies."""
        self._repo = system_state_repo

    async def init(self) -> dict[str, object]:
        """Generate a master key and root token once."""
        await self._repo.lock_init()
        if await self._repo.get() is not None:
            msg = "Vault is already initialized"
            raise ValueError(msg)

        master_key = Fernet.generate_key()
        root_token = app_config.ROOT_TOKEN or secrets.token_urlsafe(32)

        row = await self._repo.create(
            master_key_hash=hash_sha256(master_key),
            root_token_hash=hash_sha256(root_token),
        )

        seal_state.loaded = True
        seal_state.initialized = True
        seal_state.sealed = False
        seal_state.master_key = master_key
        seal_state.master_key_hash = row.master_key_hash
        seal_state.root_token_hash = row.root_token_hash

        return {"keys": [master_key.decode()], "root_token": root_token}

    async def unseal(self, key: str) -> dict[str, object]:
        """Unseal the vault with the master key."""
        if not seal_state.initialized:
            msg = "Vault is not initialized"
            raise ValueError(msg)
        if not seal_state.master_key_hash:
            msg = "Master key is not configured"
            raise ValueError(msg)
        if hash_sha256(key.encode()) != seal_state.master_key_hash:
            msg = "Invalid master key"
            raise ValueError(msg)

        await self._repo.set_sealed(False)
        seal_state.sealed = False
        seal_state.master_key = key.encode()
        return {"sealed": False, "message": "Vault unsealed"}

    async def seal(self) -> dict[str, object]:
        """Seal the vault, dropping the master key from memory."""
        seal_state.sealed = True
        seal_state.master_key = None
        await self._repo.set_sealed(True)
        return {"sealed": True}

    async def ensure_loaded(self) -> None:
        """Load persisted state once; the master key is never restored from DB."""
        if seal_state.loaded:
            return

        row = await self._repo.get()
        if row is not None:
            seal_state.initialized = True
            seal_state.master_key_hash = row.master_key_hash
            seal_state.root_token_hash = row.root_token_hash

        # Master key is not persisted, so a fresh process always starts sealed.
        seal_state.sealed = True
        seal_state.master_key = None

        if (
            app_config.AUTO_UNSEAL
            and app_config.MASTER_KEY
            and seal_state.master_key_hash
            and hash_sha256(app_config.MASTER_KEY.encode())
            == seal_state.master_key_hash
        ):
            seal_state.sealed = False
            seal_state.master_key = app_config.MASTER_KEY.encode()

        seal_state.loaded = True
