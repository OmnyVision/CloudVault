from typing import TYPE_CHECKING

from sqlalchemy import select

from app.repositories.entities.tables import Policy

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession


class PolicyRepository:
    """Data access for Policy entities."""

    def __init__(self, session: AsyncSession) -> None:
        """Bind the database session."""
        self._session = session

    async def add(self, policy: Policy) -> Policy:
        """Persist a new policy."""
        self._session.add(policy)
        await self._session.commit()
        await self._session.refresh(policy)
        return policy

    async def get_by_name(self, name: str) -> Policy | None:
        """Fetch a policy by name."""
        result = await self._session.execute(select(Policy).where(Policy.name == name))
        return result.scalar_one_or_none()

    async def get_by_names(self, names: list[str]) -> list[Policy]:
        """Fetch policies by their names."""
        result = await self._session.execute(
            select(Policy).where(Policy.name.in_(names))
        )
        return list(result.scalars().all())

    async def list(self) -> list[Policy]:
        """List all policies."""
        result = await self._session.execute(select(Policy).order_by(Policy.name))
        return list(result.scalars().all())

    async def save(self, policy: Policy) -> Policy:
        """Commit changes to an existing policy."""
        await self._session.commit()
        await self._session.refresh(policy)
        return policy

    async def delete(self, policy: Policy) -> None:
        """Delete a policy."""
        await self._session.delete(policy)
        await self._session.commit()
