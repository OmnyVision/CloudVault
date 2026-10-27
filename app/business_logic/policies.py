from fnmatch import fnmatch

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.identity import Identity
from app.repositories.entities.tables import Policy


class PolicyService:
    """Service for managing and checking named access policies."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def check_permission(
        self, identity: Identity, path: str, action: str
    ) -> bool:
        """Check if an identity has permission for an action on a path."""
        if identity.is_admin:
            return True
        if not identity.policies:
            return False

        result = await self._session.execute(
            select(Policy).where(Policy.name.in_(identity.policies)),
        )
        policies = result.scalars().all()

        for policy in policies:
            for rule in policy.rules or []:
                rule_path = rule.get("path")
                capabilities = rule.get("capabilities") or []
                if rule_path and fnmatch(path, rule_path) and action in capabilities:
                    return True

        return False

    async def create_policy(self, name: str, rules: list[dict]) -> Policy:
        """Create a new named policy."""
        policy = Policy(name=name, rules=rules)
        self._session.add(policy)
        await self._session.commit()
        await self._session.refresh(policy)
        return policy

    async def get_policy(self, name: str) -> Policy | None:
        """Fetch a policy by name."""
        result = await self._session.execute(select(Policy).where(Policy.name == name))
        return result.scalar_one_or_none()

    async def update_policy(self, name: str, rules: list[dict]) -> Policy | None:
        """Update the rules of an existing named policy."""
        policy = await self.get_policy(name)
        if not policy:
            return None
        policy.rules = rules
        await self._session.commit()
        await self._session.refresh(policy)
        return policy

    async def list_policies(self) -> list[Policy]:
        """List all policies."""
        result = await self._session.execute(select(Policy).order_by(Policy.name))
        return list(result.scalars().all())

    async def delete_policy(self, name: str) -> bool:
        """Delete a policy by name."""
        policy = await self.get_policy(name)
        if not policy:
            return False
        await self._session.delete(policy)
        await self._session.commit()
        return True
