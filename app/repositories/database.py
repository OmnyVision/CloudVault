from contextlib import asynccontextmanager
from typing import TYPE_CHECKING

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config.config import database_config

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator


class DatabaseClient:
    """Async database client with connection pooling."""

    def __init__(self) -> None:
        """Defer engine creation until first use."""
        self.engine = None
        self.factory: async_sessionmaker[AsyncSession] | None = None

    @asynccontextmanager
    async def get_session(self) -> AsyncGenerator[AsyncSession]:
        """Roll back incomplete transactions and release connections on exit."""
        if self.factory is None:
            if not database_config.PG_DSN:
                msg = "PG_DSN is not configured"
                raise RuntimeError(msg)
            self.engine = create_async_engine(
                str(database_config.PG_DSN),
                pool_size=database_config.POOL_SIZE,
                max_overflow=10,
                pool_pre_ping=True,
                hide_parameters=True,
                connect_args={"timeout": 5},
            )
            self.factory = async_sessionmaker(self.engine, expire_on_commit=False)
        async with self.factory() as session:
            yield session

    async def close(self) -> None:
        """Dispose the engine and close all connections."""
        if self.engine is not None:
            await self.engine.dispose()
            self.engine = None
            self.factory = None


database_client = DatabaseClient()
