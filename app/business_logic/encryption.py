import json
from typing import Any

from cryptography.fernet import Fernet

from app.business_logic.seal import seal_state


class SecretEncryption:
    """Encrypt and decrypt secrets using Fernet with the in-memory master key."""

    def _get_fernet(self) -> Fernet:
        if seal_state.master_key is None:
            msg = "Vault is sealed"
            raise RuntimeError(msg)
        return Fernet(seal_state.master_key)

    def encrypt(self, data: dict[str, Any]) -> str:
        """Encrypt a dictionary to a base64-encoded string."""
        raw = json.dumps(data).encode()
        return self._get_fernet().encrypt(raw).decode()

    def decrypt(self, encrypted: str) -> dict[str, Any]:
        """Decrypt a base64-encoded string back to a dictionary."""
        raw = self._get_fernet().decrypt(encrypted.encode())
        return json.loads(raw.decode())
