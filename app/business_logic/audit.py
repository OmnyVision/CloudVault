from datetime import UTC, datetime
from typing import TYPE_CHECKING

from app.repositories.entities.tables import AuditLog

if TYPE_CHECKING:
    from app.models.identity import Identity
    from app.repositories.audit import AuditRepository


class AuditService:
    """Service for logging actions to the audit log."""

    def __init__(self, audit_repo: AuditRepository) -> None:
        """Bind service dependencies."""
        self._repo = audit_repo

    async def log(
        self,
        identity: Identity | None,
        action: str,
        path: str | None = None,
        status_code: int | None = None,
        ip: str | None = None,
    ) -> None:
        """Record an action in the audit log (never log secret values)."""
        user_id = identity.user_id if identity and identity.kind == "user" else None
        app_role_id = (
            identity.app_role_id if identity and identity.kind == "approle" else None
        )

        timestamp = datetime.now(UTC).replace(tzinfo=None)
        await self._repo.add(
            AuditLog(
                actor_name=identity.actor_name if identity else None,
                user_id=user_id,
                app_role_id=app_role_id,
                action=action,
                path=path,
                ip_address=ip,
                status_code=status_code,
                timestamp=timestamp,
            )
        )

    async def list_logs(self, limit: int = 200) -> list[AuditLog]:
        """List the most recent audit log entries."""
        return await self._repo.list(limit)
