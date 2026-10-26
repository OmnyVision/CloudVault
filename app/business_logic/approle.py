import secrets
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.business_logic.seal import hash_sha256
from app.repositories.entities.tables import AppRole


class AppRoleService:
    """Service for managing AppRole identities."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create_role(
        self,
        name: str,
        token_ttl: int = 1800,
        policies: list[str] | None = None,
    ) -> tuple[AppRole, str]:
        """Create an AppRole and return it together with the one-time secret_id."""
        role_id = str(uuid.uuid4())
        secret_id = secrets.token_urlsafe(32)
        role = AppRole(
            name=name,
            role_id=role_id,
            secret_id_hash=hash_sha256(secret_id),
            token_ttl=token_ttl,
            policies=policies or [],
        )
        self._session.add(role)
        await self._session.commit()
        await self._session.refresh(role)
        return role, secret_id

    async def list_roles(self) -> list[AppRole]:
        """List all AppRoles."""
        result = await self._session.execute(select(AppRole).order_by(AppRole.name))
        return list(result.scalars().all())

    async def get_role_by_name(self, name: str) -> AppRole | None:
        """Fetch an AppRole by name."""
        result = await self._session.execute(
            select(AppRole).where(AppRole.name == name)
        )
        return result.scalar_one_or_none()

    async def delete_role(self, name: str) -> bool:
        """Delete an AppRole by name."""
        role = await self.get_role_by_name(name)
        if not role:
            return False
        await self._session.delete(role)
        await self._session.commit()
        return True
