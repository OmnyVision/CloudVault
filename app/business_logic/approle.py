import secrets
import uuid
from typing import TYPE_CHECKING

from app.business_logic.seal import hash_sha256
from app.repositories.entities.tables import AppRole

if TYPE_CHECKING:
    from app.repositories.app_roles import AppRoleRepository


class AppRoleService:
    """Service for managing AppRole identities."""

    def __init__(self, approle_repo: AppRoleRepository) -> None:
        """Bind service dependencies."""
        self._repo = approle_repo

    async def create_role(
        self,
        name: str,
        token_ttl: int = 1800,
        policies: list[str] | None = None,
    ) -> tuple[AppRole, str]:
        """Create an AppRole and return it together with the one-time secret_id."""
        role_id = str(uuid.uuid4())
        secret_id = secrets.token_urlsafe(32)
        role = await self._repo.add(
            AppRole(
                name=name,
                role_id=role_id,
                secret_id_hash=hash_sha256(secret_id),
                token_ttl=token_ttl,
                policies=policies or [],
            )
        )
        return role, secret_id

    async def list_roles(self) -> list[AppRole]:
        """List all AppRoles."""
        return await self._repo.list()

    async def get_role_by_name(self, name: str) -> AppRole | None:
        """Fetch an AppRole by name."""
        return await self._repo.get_by_name(name)

    async def delete_role(self, name: str) -> bool:
        """Delete an AppRole by name."""
        role = await self._repo.get_by_name(name)
        if not role:
            return False
        await self._repo.delete(role)
        return True
