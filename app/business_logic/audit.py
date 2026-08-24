from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import insert

from app.repositories.entities.tables import AuditLog


class AuditService:
    """Service for logging actions to the audit log."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def log(
        self,
        user_id: int | None,
        action: str,
        path: str | None = None,
        ip: str | None = None,
    ) -> None:
        """Record an action in the audit log."""
        # Strip timezone info since DB column is DateTime without timezone
        timestamp = datetime.now(timezone.utc).replace(tzinfo=None)
        await self._session.execute(
            insert(AuditLog).values(
                user_id=user_id,
                action=action,
                path=path,
                ip_address=ip,
                timestamp=timestamp,
            ),
        )
        await self._session.commit()
