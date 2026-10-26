import hashlib
import secrets

from cryptography.fernet import Fernet
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.config import app_config
from app.repositories.entities.tables import SystemState


def hash_sha256(value: str | bytes) -> str:
    """Return the SHA-256 hex digest of a string or bytes value."""
    if isinstance(value, str):
        value = value.encode()
    return hashlib.sha256(value).hexdigest()


class SealState:
    """In-memory seal state (master key is never persisted)."""

    def __init__(self) -> None:
        self.loaded: bool = False
        self.initialized: bool = False
        self.sealed: bool = True
        self.master_key: bytes | None = None
        self.master_key_hash: str | None = None
        self.root_token_hash: str | None = None


seal_state = SealState()


class SealService:
    """Manage init/unseal/seal lifecycle and the in-memory master key."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def init(self) -> dict:
        """Initialize the vault: generate a master key and root token (returned once)."""
        result = await self._session.execute(select(SystemState))
        if result.scalar_one_or_none() is not None:
            msg = "Vault is already initialized"
            raise ValueError(msg)

        master_key = Fernet.generate_key()
        root_token = app_config.ROOT_TOKEN or secrets.token_urlsafe(32)

        row = SystemState(
            sealed=False,
            master_key_hash=hash_sha256(master_key),
            root_token_hash=hash_sha256(root_token),
        )
        self._session.add(row)
        await self._session.commit()

        seal_state.loaded = True
        seal_state.initialized = True
        seal_state.sealed = False
        seal_state.master_key = master_key
        seal_state.master_key_hash = row.master_key_hash
        seal_state.root_token_hash = row.root_token_hash

        return {"keys": [master_key.decode()], "root_token": root_token}

    async def unseal(self, key: str) -> dict:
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

        seal_state.sealed = False
        seal_state.master_key = key.encode()
        await self._set_sealed(False)
        return {"sealed": False, "message": "Vault unsealed"}

    async def seal(self) -> dict:
        """Seal the vault, dropping the master key from memory."""
        seal_state.sealed = True
        seal_state.master_key = None
        await self._set_sealed(True)
        return {"sealed": True}

    async def ensure_loaded(self) -> None:
        """Load persisted state once; the master key is never restored from DB."""
        if seal_state.loaded:
            return

        result = await self._session.execute(select(SystemState))
        row = result.scalar_one_or_none()
        if row is not None:
            seal_state.initialized = True
            seal_state.master_key_hash = row.master_key_hash
            seal_state.root_token_hash = row.root_token_hash

        # Master key is not persisted, so a fresh process always starts sealed.
        seal_state.sealed = True
        seal_state.master_key = None

        if app_config.AUTO_UNSEAL and app_config.MASTER_KEY:
            if (
                seal_state.master_key_hash
                and hash_sha256(app_config.MASTER_KEY.encode())
                == seal_state.master_key_hash
            ):
                seal_state.sealed = False
                seal_state.master_key = app_config.MASTER_KEY.encode()

        seal_state.loaded = True

    async def _set_sealed(self, sealed: bool) -> None:
        result = await self._session.execute(select(SystemState))
        row = result.scalar_one_or_none()
        if row is not None:
            row.sealed = sealed
            await self._session.commit()
