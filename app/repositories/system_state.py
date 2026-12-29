from typing import TYPE_CHECKING

from sqlalchemy import select, text

from app.repositories.entities.tables import SystemState

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession


class SystemStateRepository:
    """Data access for the SystemState entity."""

    def __init__(self, session: AsyncSession) -> None:
        """Bind the database session."""
        self._session = session

    async def lock_init(self) -> None:
        """Serialize initialization across connections."""
        _ = await self._session.execute(
            text("LOCK TABLE system_state IN EXCLUSIVE MODE")
        )

    async def get(self) -> SystemState | None:
        """Fetch the single system state row (if any)."""
        result = await self._session.execute(select(SystemState))
        return result.scalar_one_or_none()

    async def create(self, master_key_hash: str, root_token_hash: str) -> SystemState:
        """Create the system state row (unsealed)."""
        row = SystemState(
            sealed=False,
            master_key_hash=master_key_hash,
            root_token_hash=root_token_hash,
        )
        self._session.add(row)
        await self._session.commit()
        return row

    async def set_sealed(self, sealed: bool) -> None:
        """Update the sealed flag."""
        result = await self._session.execute(select(SystemState))
        row = result.scalar_one_or_none()
        if row is not None:
            row.sealed = sealed
            await self._session.commit()
