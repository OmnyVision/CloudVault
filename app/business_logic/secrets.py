from datetime import timedelta
from typing import TYPE_CHECKING

from app.business_logic.encryption import SecretEncryption
from app.repositories.entities.tables import Secret, utc_now

if TYPE_CHECKING:
    from app.business_logic.audit import AuditService
    from app.business_logic.policies import PolicyService
    from app.models.identity import Identity
    from app.repositories.secrets import SecretRepository


class SecretService:
    """KV v2 secret engine: versioned, encrypted, global-by-path secrets."""

    def __init__(
        self,
        secret_repo: SecretRepository,
        policy_service: PolicyService,
        audit_service: AuditService,
    ) -> None:
        """Bind service dependencies."""
        self._secret_repo = secret_repo
        self._policy_service = policy_service
        self._audit_service = audit_service
        self._encryption = SecretEncryption()

    async def _require_permission(
        self, identity: Identity, path: str, action: str
    ) -> None:
        if not await self._policy_service.check_permission(identity, path, action):
            await self._audit_service.log(
                identity, "permission_denied", path, status_code=403
            )
            msg = "Permission denied"
            raise PermissionError(msg)

    async def write_secret(
        self,
        path: str,
        data: dict[str, object],
        identity: Identity,
        ttl: int | None = None,
    ) -> tuple[Secret, int]:
        """Create or update a secret, creating a new version."""
        policy_path = f"secret/data/{path}"
        await self._require_permission(identity, policy_path, "write")

        await self._secret_repo.lock_path(path)
        encrypted = self._encryption.encrypt(data)
        expires_at = utc_now() + timedelta(seconds=ttl) if ttl else None

        secret = await self._secret_repo.get_by_path(path)

        if secret:
            version = (secret.current_version or 0) + 1
            _ = await self._secret_repo.add_version(secret.id, version, encrypted)
            secret.current_version = version
            secret.updated_at = utc_now()
            secret.expires_at = expires_at
            secret.is_deleted = False
            action = "secret_update"
        else:
            version = 1
            secret = await self._secret_repo.create(path, version, expires_at)
            _ = await self._secret_repo.add_version(secret.id, version, encrypted)
            action = "secret_create"

        await self._audit_service.log(identity, action, policy_path, status_code=201)
        return secret, version

    async def read_secret(
        self,
        path: str,
        identity: Identity,
        version: int | None = None,
    ) -> dict[str, object]:
        """Read and decrypt a secret (latest or specific version)."""
        policy_path = f"secret/data/{path}"
        await self._require_permission(identity, policy_path, "read")

        secret = await self._secret_repo.get_by_path(path)
        if not secret:
            msg = f"Secret not found: {path}"
            raise ValueError(msg)
        if secret.expires_at and secret.expires_at < utc_now():
            msg = f"Secret expired: {path}"
            raise ValueError(msg)

        target_version = version if version is not None else secret.current_version
        secret_version = await self._secret_repo.get_version(secret.id, target_version)
        if not secret_version:
            msg = f"Version {target_version} not found for {path}"
            raise ValueError(msg)
        if secret_version.deleted_at is not None:
            msg = f"Secret deleted: {path}"
            raise ValueError(msg)

        data = self._encryption.decrypt(secret_version.encrypted_value)
        await self._audit_service.log(
            identity, "secret_read", policy_path, status_code=200
        )

        return {
            "data": data,
            "metadata": {
                "path": path,
                "version": target_version,
                "created_at": secret_version.created_at,
                "deleted": False,
            },
        }

    async def list_versions(self, path: str, identity: Identity) -> dict[str, object]:
        """List all versions of a secret with their metadata."""
        policy_path = f"secret/data/{path}"
        await self._require_permission(identity, policy_path, "read")

        secret = await self._secret_repo.get_by_path(path)
        if not secret:
            msg = f"Secret not found: {path}"
            raise ValueError(msg)

        versions = await self._secret_repo.list_versions(secret.id)

        return {
            "path": path,
            "current_version": secret.current_version,
            "is_deleted": secret.is_deleted,
            "created_at": secret.created_at,
            "updated_at": secret.updated_at,
            "versions": [
                {
                    "version": v.version,
                    "created_at": v.created_at,
                    "deleted_at": v.deleted_at,
                    "is_current": v.version == secret.current_version,
                }
                for v in versions
            ],
        }

    async def list_secret_entries(
        self, prefix: str, identity: Identity
    ) -> list[dict[str, object]]:
        """List secrets (with metadata) readable by the identity, filtered by prefix."""
        secrets = await self._secret_repo.list_all()

        entries: list[dict[str, object]] = []
        for secret in secrets:
            if prefix and not secret.path.startswith(prefix):
                continue
            if secret.expires_at and secret.expires_at < utc_now():
                continue
            if not await self._policy_service.check_permission(
                identity, f"secret/data/{secret.path}", "read"
            ):
                continue
            entries.append(
                {
                    "path": secret.path,
                    "current_version": secret.current_version,
                    "is_deleted": secret.is_deleted,
                    "created_at": secret.created_at,
                    "updated_at": secret.updated_at,
                }
            )

        await self._audit_service.log(
            identity, "secret_list", f"secret/data/{prefix}", status_code=200
        )
        return entries

    async def delete_secret(self, path: str, identity: Identity) -> None:
        """Soft-delete the current version of a secret."""
        policy_path = f"secret/data/{path}"
        await self._require_permission(identity, policy_path, "delete")
        await self._secret_repo.lock_path(path)

        secret = await self._secret_repo.get_by_path(path)
        if not secret:
            msg = f"Secret not found: {path}"
            raise ValueError(msg)

        secret_version = await self._secret_repo.get_version(
            secret.id, secret.current_version
        )
        if secret_version and secret_version.deleted_at is None:
            secret_version.deleted_at = utc_now()
        secret.is_deleted = True

        await self._audit_service.log(
            identity, "secret_delete", policy_path, status_code=204
        )

    async def undelete_secret(
        self,
        path: str,
        identity: Identity,
        version: int | None = None,
    ) -> None:
        """Restore a soft-deleted secret version."""
        policy_path = f"secret/data/{path}"
        await self._require_permission(identity, policy_path, "delete")
        await self._secret_repo.lock_path(path)

        secret = await self._secret_repo.get_by_path(path)
        if not secret:
            msg = f"Secret not found: {path}"
            raise ValueError(msg)

        target_version = version if version is not None else secret.current_version
        secret_version = await self._secret_repo.get_version(secret.id, target_version)
        if not secret_version:
            msg = f"Version {target_version} not found for {path}"
            raise ValueError(msg)

        secret_version.deleted_at = None
        if target_version == secret.current_version:
            secret.is_deleted = False

        await self._audit_service.log(
            identity, "secret_undelete", policy_path, status_code=200
        )

    async def list_secrets(self, prefix: str, identity: Identity) -> list[str]:
        """List immediate child keys under a prefix (no values)."""
        policy_path = f"secret/metadata/{prefix}"
        await self._require_permission(identity, policy_path, "list")

        normalized = prefix.rstrip("/")
        secrets = await self._secret_repo.list_by_prefix(prefix)

        keys: set[str] = set()
        for secret in secrets:
            if secret.expires_at and secret.expires_at <= utc_now():
                continue
            rest = (
                secret.path[len(normalized) :]
                if secret.path.startswith(normalized)
                else secret.path
            )
            rest = rest.lstrip("/")
            if not rest:
                continue
            keys.add(rest.split("/")[0])

        await self._audit_service.log(
            identity, "secret_list", policy_path, status_code=200
        )
        return sorted(keys)
