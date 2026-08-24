from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.business_logic.audit import AuditService
from app.business_logic.encryption import SecretEncryption
from app.business_logic.policies import PolicyService
from app.repositories.entities.tables import Secret, SecretVersion, User


class SecretService:
    """Service for managing encrypted secrets with versioning and policy enforcement."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._encryption = SecretEncryption()
        self._policy_service = PolicyService(session)
        self._audit_service = AuditService(session)

    async def create_secret(
        self,
        path: str,
        data: dict,
        user: User,
        ttl: int | None = None,
    ) -> Secret:
        """Create or update a secret at the given path."""
        if not await self._policy_service.check_permission(user.id, path, "write"):
            msg = f"User {user.id} does not have write permission for {path}"
            raise PermissionError(msg)

        encrypted = self._encryption.encrypt(data)
        expires_at = None
        if ttl:
            expires_at = datetime.utcnow() + timedelta(seconds=ttl)

        result = await self._session.execute(
            select(Secret).where(Secret.path == path, Secret.owner_id == user.id),
        )
        secret = result.scalar_one_or_none()

        if secret:
            # Count existing versions via query instead of relationship access
            count_result = await self._session.execute(
                select(func.count(SecretVersion.id)).where(SecretVersion.secret_id == secret.id),
            )
            version = (count_result.scalar_one() or 0) + 1

            secret_version = SecretVersion(
                secret_id=secret.id,
                version=version,
                encrypted_value=secret.encrypted_value,
            )
            self._session.add(secret_version)

            secret.encrypted_value = encrypted
            secret.updated_at = datetime.utcnow()
            secret.expires_at = expires_at
            action = "secret_update"
        else:
            secret = Secret(
                path=path,
                encrypted_value=encrypted,
                owner_id=user.id,
                expires_at=expires_at,
            )
            self._session.add(secret)
            action = "secret_create"

        await self._session.commit()
        await self._session.refresh(secret)

        await self._audit_service.log(
            user_id=user.id,
            action=action,
            path=path,
        )

        return secret

    async def get_secret_info(self, path: str) -> Secret | None:
        """Fetch a secret by path without decrypting."""
        result = await self._session.execute(
            select(Secret).where(Secret.path == path),
        )
        return result.scalar_one_or_none()

    async def get_secret(
        self,
        path: str,
        user: User,
        version: int | None = None,
    ) -> dict:
        """Retrieve and decrypt a secret."""
        if not await self._policy_service.check_permission(user.id, path, "read"):
            msg = f"User {user.id} does not have read permission for {path}"
            raise PermissionError(msg)

        if version is not None:
            result = await self._session.execute(
                select(SecretVersion)
                .join(Secret)
                .where(Secret.path == path)
                .where(SecretVersion.version == version),
            )
            secret_version = result.scalar_one_or_none()
            if not secret_version:
                msg = f"Version {version} not found for {path}"
                raise ValueError(msg)
            encrypted_value = secret_version.encrypted_value
        else:
            result = await self._session.execute(
                select(Secret).where(Secret.path == path),
            )
            secret = result.scalar_one_or_none()
            if not secret:
                msg = f"Secret not found: {path}"
                raise ValueError(msg)
            if secret.expires_at and secret.expires_at < datetime.utcnow():
                msg = f"Secret expired: {path}"
                raise ValueError(msg)
            encrypted_value = secret.encrypted_value

        await self._audit_service.log(
            user_id=user.id,
            action="secret_read",
            path=path,
        )

        return self._encryption.decrypt(encrypted_value)

    async def delete_secret(self, path: str, user: User) -> None:
        """Delete a secret and all its versions."""
        if not await self._policy_service.check_permission(user.id, path, "delete"):
            msg = f"User {user.id} does not have delete permission for {path}"
            raise PermissionError(msg)

        result = await self._session.execute(
            select(Secret).where(Secret.path == path),
        )
        secret = result.scalar_one_or_none()
        if not secret:
            msg = f"Secret not found: {path}"
            raise ValueError(msg)

        await self._session.delete(secret)
        await self._session.commit()

        await self._audit_service.log(
            user_id=user.id,
            action="secret_delete",
            path=path,
        )

    async def list_secrets(
        self,
        prefix: str,
        user: User,
        limit: int = 100,
        offset: int = 0,
    ) -> tuple[list[Secret], int]:
        """List secrets matching a prefix with pagination."""
        count_result = await self._session.execute(
            select(func.count(Secret.id)).where(Secret.path.like(f"{prefix}%")),
        )
        total = count_result.scalar_one()

        result = await self._session.execute(
            select(Secret)
            .where(Secret.path.like(f"{prefix}%"))
            .order_by(Secret.path)
            .limit(limit)
            .offset(offset),
        )
        secrets = list(result.scalars().all())

        # Filter by permission
        filtered = []
        for secret in secrets:
            if await self._policy_service.check_permission(user.id, secret.path, "read"):
                filtered.append(secret)

        await self._audit_service.log(
            user_id=user.id,
            action="secret_list",
            path=prefix,
        )

        return filtered, total

    def mask_secret(self, data: dict) -> dict:
        """Mask sensitive values in a secret dictionary."""
        masked = {}
        for key, value in data.items():
            if isinstance(value, str) and len(value) > 4:
                masked[key] = value[:2] + "***" + value[-2:]
            else:
                masked[key] = "***"
        return masked
