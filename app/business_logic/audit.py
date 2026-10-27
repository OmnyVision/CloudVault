from datetime import datetime, UTC

from sqlalchemy import insert, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.identity import Identity
from app.repositories.entities.tables import AuditLog


class AuditService:
    """Service for logging actions to the audit log."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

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
        await self._session.execute(
            insert(AuditLog).values(
                user_id=user_id,
                app_role_id=app_role_id,
                action=action,
                path=path,
                ip_address=ip,
                status_code=status_code,
                timestamp=timestamp,
            ),
        )
        await self._session.commit()

    async def list_logs(self, limit: int = 200) -> list[AuditLog]:
        """List the most recent audit log entries."""
        result = await self._session.execute(
            select(AuditLog).order_by(AuditLog.timestamp.desc()).limit(limit)
        )
        return list(result.scalars().all())
