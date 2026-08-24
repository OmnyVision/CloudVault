from fnmatch import fnmatch

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.entities.tables import Policy


class PolicyService:
    """Service for managing and checking access policies."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def check_permission(
        self,
        user_id: int,
        path: str,
        action: str,
    ) -> bool:
        """Check if a user has permission for an action on a path."""
        result = await self._session.execute(
            select(Policy).where(Policy.user_id == user_id),
        )
        policies = result.scalars().all()

        for policy in policies:
            if fnmatch(path, policy.path):
                permissions = policy.permissions.split(",")
                if action in permissions or "*" in permissions:
                    return True

        return False

    async def create_policy(
        self,
        user_id: int,
        path: str,
        permissions: str,
    ) -> Policy:
        """Create a new policy."""
        policy = Policy(user_id=user_id, path=path, permissions=permissions)
        self._session.add(policy)
        await self._session.commit()
        await self._session.refresh(policy)
        return policy

    async def get_policies(self, user_id: int) -> list[Policy]:
        """List all policies for a user."""
        result = await self._session.execute(
            select(Policy).where(Policy.user_id == user_id),
        )
        return list(result.scalars().all())

    async def delete_policy(self, policy_id: int, user_id: int) -> bool:
        """Delete a policy if it belongs to the user."""
        result = await self._session.execute(
            select(Policy).where(Policy.id == policy_id, Policy.user_id == user_id),
        )
        policy = result.scalar_one_or_none()
        if not policy:
            return False

        await self._session.delete(policy)
        await self._session.commit()
        return True
