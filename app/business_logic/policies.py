from fnmatch import fnmatch
from typing import TYPE_CHECKING

from app.repositories.entities.tables import Policy

if TYPE_CHECKING:
    from app.models.identity import Identity
    from app.repositories.policies import PolicyRepository


class PolicyService:
    """Service for managing and checking named access policies."""

    def __init__(self, policy_repo: PolicyRepository) -> None:
        """Bind service dependencies."""
        self._repo = policy_repo

    async def check_permission(
        self, identity: Identity, path: str, action: str
    ) -> bool:
        """Check if an identity has permission for an action on a path."""
        if identity.is_admin:
            return True
        if not identity.policies:
            return False

        policies = await self._repo.get_by_names(identity.policies)

        for policy in policies:
            for rule in policy.rules or []:
                rule_path = rule.get("path")
                capabilities = rule.get("capabilities") or []
                if (
                    isinstance(rule_path, str)
                    and isinstance(capabilities, list)
                    and fnmatch(path, rule_path)
                    and action in capabilities
                ):
                    return True

        return False

    async def create_policy(self, name: str, rules: list[dict[str, object]]) -> Policy:
        """Create a new named policy."""
        return await self._repo.add(Policy(name=name, rules=rules))

    async def get_policy(self, name: str) -> Policy | None:
        """Fetch a policy by name."""
        return await self._repo.get_by_name(name)

    async def update_policy(
        self, name: str, rules: list[dict[str, object]]
    ) -> Policy | None:
        """Update the rules of an existing named policy."""
        policy = await self._repo.get_by_name(name)
        if not policy:
            return None
        policy.rules = rules
        return await self._repo.save(policy)

    async def list_policies(self) -> list[Policy]:
        """List all policies."""
        return await self._repo.list()

    async def delete_policy(self, name: str) -> bool:
        """Delete a policy by name."""
        policy = await self._repo.get_by_name(name)
        if not policy:
            return False
        await self._repo.delete(policy)
        return True
