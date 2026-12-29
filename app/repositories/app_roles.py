from typing import TYPE_CHECKING

from sqlalchemy import select

from app.repositories.entities.tables import AppRole

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession


class AppRoleRepository:
    """Data access for AppRole entities."""

    def __init__(self, session: AsyncSession) -> None:
        """Bind the database session."""
        self._session = session

    async def add(self, role: AppRole) -> AppRole:
        """Persist a new AppRole."""
        self._session.add(role)
        await self._session.commit()
        await self._session.refresh(role)
        return role

    async def get_by_name(self, name: str) -> AppRole | None:
        """Fetch an AppRole by name."""
        result = await self._session.execute(
            select(AppRole).where(AppRole.name == name)
        )
        return result.scalar_one_or_none()

    async def get_by_role_id(self, role_id: str) -> AppRole | None:
        """Fetch an AppRole by its public role_id."""
        result = await self._session.execute(
            select(AppRole).where(AppRole.role_id == role_id)
        )
        return result.scalar_one_or_none()

    async def list(self) -> list[AppRole]:
        """List all AppRoles."""
        result = await self._session.execute(select(AppRole).order_by(AppRole.name))
        return list(result.scalars().all())

    async def delete(self, role: AppRole) -> None:
        """Delete an AppRole."""
        await self._session.delete(role)
        await self._session.commit()
