import base64
import json
import logging
import secrets

from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

from app.config.config import app_config

logger = logging.getLogger(__name__)


class SecretEncryption:
    """Encrypt and decrypt secrets using Fernet (AES-128 in CBC mode with PKCS7 padding)."""

    def __init__(self) -> None:
        secret_key = app_config.SECRET_KEY
        if not secret_key:
            msg = "SECRET_KEY is not configured"
            raise RuntimeError(msg)

        self._fernet = self._derive_fernet(secret_key)

    @staticmethod
    def _derive_fernet(secret_key: str) -> Fernet:
        """Derive a Fernet key from a password using PBKDF2."""
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=b"cloudvault-static-salt-v1",
            iterations=100_000,
        )
        key = base64.urlsafe_b64encode(kdf.derive(secret_key.encode()))
        return Fernet(key)

    def encrypt(self, data: dict) -> str:
        """Encrypt a dictionary to a base64-encoded string."""
        raw = json.dumps(data).encode()
        encrypted = self._fernet.encrypt(raw)
        return encrypted.decode()

    def decrypt(self, encrypted: str) -> dict:
        """Decrypt a base64-encoded string back to a dictionary."""
        raw = self._fernet.decrypt(encrypted.encode())
        return json.loads(raw.decode())

    @staticmethod
    def generate_master_key() -> bytes:
        """Generate a new random master key suitable for Fernet."""
        return Fernet.generate_key()

    @staticmethod
    def create_key_from_password(password: str, salt: bytes | None = None) -> bytes:
        """Create a Fernet key from a user password."""
        if salt is None:
            salt = secrets.token_bytes(16)
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=100_000,
        )
        return base64.urlsafe_b64encode(kdf.derive(password.encode()))
