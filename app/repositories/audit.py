from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import insert, select

from app.repositories.entities.tables import AuditLog

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession


class AuditRepository:
    """Data access for AuditLog entities."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(
        self,
        user_id: int | None,
        app_role_id: int | None,
        action: str,
        path: str | None,
        ip: str | None,
        status_code: int | None,
        timestamp: datetime,
    ) -> None:
        """Insert an audit log entry."""
        await self._session.execute(
            insert(AuditLog).values(
                user_id=user_id,
                app_role_id=app_role_id,
                action=action,
                path=path,
                ip_address=ip,
                status_code=status_code,
                timestamp=timestamp,
            )
        )
        await self._session.commit()

    async def list(self, limit: int) -> list[AuditLog]:
        """List the most recent audit log entries."""
        result = await self._session.execute(
            select(AuditLog).order_by(AuditLog.timestamp.desc()).limit(limit)
        )
        return list(result.scalars().all())
