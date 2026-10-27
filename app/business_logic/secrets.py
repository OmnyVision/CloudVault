from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.business_logic.audit import AuditService
from app.business_logic.encryption import SecretEncryption
from app.business_logic.policies import PolicyService
from app.models.identity import Identity
from app.repositories.entities.tables import Secret, SecretVersion


class SecretService:
    """KV v2 secret engine: versioned, encrypted, global-by-path secrets."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._encryption = SecretEncryption()
        self._policy_service = PolicyService(session)
        self._audit_service = AuditService(session)

    async def _require_permission(
        self, identity: Identity, path: str, action: str
    ) -> None:
        if not await self._policy_service.check_permission(identity, path, action):
            await self._audit_service.log(
                identity, "permission_denied", path, status_code=403
            )
            msg = f"Identity {identity.subject} does not have {action} permission for {path}"
            raise PermissionError(msg)

    async def write_secret(
        self,
        path: str,
        data: dict,
        identity: Identity,
        ttl: int | None = None,
    ) -> tuple[Secret, int]:
        """Create or update a secret, creating a new version."""
        policy_path = f"secret/data/{path}"
        await self._require_permission(identity, policy_path, "write")

        encrypted = self._encryption.encrypt(data)
        expires_at = datetime.utcnow() + timedelta(seconds=ttl) if ttl else None

        result = await self._session.execute(select(Secret).where(Secret.path == path))
        secret = result.scalar_one_or_none()

        if secret:
            version = (secret.current_version or 0) + 1
            self._session.add(
                SecretVersion(
                    secret_id=secret.id, version=version, encrypted_value=encrypted
                ),
            )
            secret.current_version = version
            secret.updated_at = datetime.utcnow()
            secret.expires_at = expires_at
            secret.is_deleted = False
            action = "secret_update"
        else:
            version = 1
            secret = Secret(
                path=path,
                current_version=version,
                expires_at=expires_at,
                is_deleted=False,
            )
            self._session.add(secret)
            await self._session.flush()
            self._session.add(
                SecretVersion(
                    secret_id=secret.id, version=version, encrypted_value=encrypted
                ),
            )
            action = "secret_create"

        await self._session.commit()
        await self._session.refresh(secret)

        await self._audit_service.log(identity, action, policy_path, status_code=201)
        return secret, version

    async def read_secret(
        self,
        path: str,
        identity: Identity,
        version: int | None = None,
    ) -> dict:
        """Read and decrypt a secret (latest or specific version)."""
        policy_path = f"secret/data/{path}"
        await self._require_permission(identity, policy_path, "read")

        result = await self._session.execute(select(Secret).where(Secret.path == path))
        secret = result.scalar_one_or_none()
        if not secret:
            msg = f"Secret not found: {path}"
            raise ValueError(msg)

        target_version = version if version is not None else secret.current_version
        result = await self._session.execute(
            select(SecretVersion).where(
                SecretVersion.secret_id == secret.id,
                SecretVersion.version == target_version,
            ),
        )
        secret_version = result.scalar_one_or_none()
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

    async def list_versions(self, path: str, identity: Identity) -> dict:
        """List all versions of a secret with their metadata."""
        policy_path = f"secret/data/{path}"
        await self._require_permission(identity, policy_path, "read")

        result = await self._session.execute(select(Secret).where(Secret.path == path))
        secret = result.scalar_one_or_none()
        if not secret:
            msg = f"Secret not found: {path}"
            raise ValueError(msg)

        result = await self._session.execute(
            select(SecretVersion)
            .where(SecretVersion.secret_id == secret.id)
            .order_by(SecretVersion.version.desc()),
        )
        versions = result.scalars().all()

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

    async def list_secret_entries(self, prefix: str, identity: Identity) -> list[dict]:
        """List secrets (with metadata) readable by the identity, filtered by prefix."""
        result = await self._session.execute(select(Secret).order_by(Secret.path))
        secrets = result.scalars().all()

        entries: list[dict] = []
        for secret in secrets:
            if prefix and not secret.path.startswith(prefix):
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

        result = await self._session.execute(select(Secret).where(Secret.path == path))
        secret = result.scalar_one_or_none()
        if not secret:
            msg = f"Secret not found: {path}"
            raise ValueError(msg)

        result = await self._session.execute(
            select(SecretVersion).where(
                SecretVersion.secret_id == secret.id,
                SecretVersion.version == secret.current_version,
            ),
        )
        secret_version = result.scalar_one_or_none()
        if secret_version and secret_version.deleted_at is None:
            secret_version.deleted_at = datetime.utcnow()
        secret.is_deleted = True
        await self._session.commit()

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

        result = await self._session.execute(select(Secret).where(Secret.path == path))
        secret = result.scalar_one_or_none()
        if not secret:
            msg = f"Secret not found: {path}"
            raise ValueError(msg)

        target_version = version if version is not None else secret.current_version
        result = await self._session.execute(
            select(SecretVersion).where(
                SecretVersion.secret_id == secret.id,
                SecretVersion.version == target_version,
            ),
        )
        secret_version = result.scalar_one_or_none()
        if not secret_version:
            msg = f"Version {target_version} not found for {path}"
            raise ValueError(msg)

        secret_version.deleted_at = None
        if target_version == secret.current_version:
            secret.is_deleted = False
        await self._session.commit()

        await self._audit_service.log(
            identity, "secret_undelete", policy_path, status_code=200
        )

    async def list_secrets(self, prefix: str, identity: Identity) -> list[str]:
        """List immediate child keys under a prefix (no values)."""
        policy_path = f"secret/metadata/{prefix}"
        await self._require_permission(identity, policy_path, "list")

        normalized = prefix.rstrip("/")
        result = await self._session.execute(
            select(Secret).where(
                Secret.path.like(f"{normalized}%"), Secret.is_deleted.is_(False)
            ),
        )
        secrets = result.scalars().all()

        keys: set[str] = set()
        for secret in secrets:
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
