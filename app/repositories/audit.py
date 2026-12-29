from typing import TYPE_CHECKING

from sqlalchemy import select

from app.repositories.entities.tables import AuditLog

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession


class AuditRepository:
    """Data access for AuditLog entities."""

    def __init__(self, session: AsyncSession) -> None:
        """Bind the database session."""
        self._session = session

    async def add(self, entry: AuditLog) -> None:
        """Commit the change and its audit record together."""
        self._session.add(entry)
        await self._session.commit()

    async def list(self, limit: int) -> list[AuditLog]:
        """List the most recent audit log entries."""
        result = await self._session.execute(
            select(AuditLog).order_by(AuditLog.timestamp.desc()).limit(limit)
        )
        return list(result.scalars().all())
