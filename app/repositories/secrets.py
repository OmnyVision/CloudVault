from typing import TYPE_CHECKING

from sqlalchemy import func, select

from app.repositories.entities.tables import Secret, SecretVersion

if TYPE_CHECKING:
    from datetime import datetime

    from sqlalchemy.ext.asyncio import AsyncSession


class SecretRepository:
    """Data access for Secret and SecretVersion entities."""

    def __init__(self, session: AsyncSession) -> None:
        """Bind the database session."""
        self._session = session

    async def lock_path(self, path: str) -> None:
        """Serialize mutations even before the first row exists."""
        _ = await self._session.execute(
            select(func.pg_advisory_xact_lock(func.hashtext(path)))
        )

    async def get_by_path(self, path: str) -> Secret | None:
        """Fetch a secret by path."""
        result = await self._session.execute(select(Secret).where(Secret.path == path))
        return result.scalar_one_or_none()

    async def list_all(self) -> list[Secret]:
        """List all secrets."""
        result = await self._session.execute(select(Secret).order_by(Secret.path))
        return list(result.scalars().all())

    async def list_by_prefix(self, prefix: str) -> list[Secret]:
        """List non-deleted secrets under a path prefix."""
        normalized = prefix.rstrip("/")
        result = await self._session.execute(
            select(Secret).where(
                Secret.path.startswith(
                    normalized + "/" if normalized else "", autoescape=True
                ),
                Secret.is_deleted.is_(False),
            )
        )
        return list(result.scalars().all())

    async def create(
        self,
        path: str,
        current_version: int,
        expires_at: datetime | None,
    ) -> Secret:
        """Create a secret and flush to obtain its id."""
        secret = Secret(
            path=path,
            current_version=current_version,
            expires_at=expires_at,
            is_deleted=False,
        )
        self._session.add(secret)
        await self._session.flush()
        return secret

    async def add_version(
        self, secret_id: int, version: int, encrypted_value: str
    ) -> SecretVersion:
        """Add a new version of a secret."""
        secret_version = SecretVersion(
            secret_id=secret_id,
            version=version,
            encrypted_value=encrypted_value,
        )
        self._session.add(secret_version)
        return secret_version

    async def get_version(self, secret_id: int, version: int) -> SecretVersion | None:
        """Fetch a specific version of a secret."""
        result = await self._session.execute(
            select(SecretVersion).where(
                SecretVersion.secret_id == secret_id,
                SecretVersion.version == version,
            )
        )
        return result.scalar_one_or_none()

    async def list_versions(self, secret_id: int) -> list[SecretVersion]:
        """List all versions of a secret (newest first)."""
        result = await self._session.execute(
            select(SecretVersion)
            .where(SecretVersion.secret_id == secret_id)
            .order_by(SecretVersion.version.desc())
        )
        return list(result.scalars().all())
