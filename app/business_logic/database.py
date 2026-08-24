from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config.config import database_config


class DatabaseClient:
    """Async database client with connection pooling."""

    def __init__(self, poolclass=None) -> None:
        self._poolclass = poolclass
        self._engine = None
        self._session_factory = None

    def _init_engine(self) -> None:
        dsn = str(database_config.PG_DSN) if database_config.PG_DSN else ""
        if not dsn:
            msg = "PG_DSN is not configured"
            raise RuntimeError(msg)

        kwargs = {}
        if self._poolclass is not None:
            from sqlalchemy import pool
            kwargs["poolclass"] = self._poolclass
        else:
            kwargs["pool_size"] = database_config.POOL_SIZE
            kwargs["max_overflow"] = 10
            kwargs["pool_pre_ping"] = True

        self._engine = create_async_engine(dsn, **kwargs)
        self._session_factory: async_sessionmaker[AsyncSession] = async_sessionmaker(
            self._engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )

    async def get_session(self) -> AsyncGenerator[AsyncSession, None]:
        """Yield an async database session."""
        if self._engine is None:
            self._init_engine()

        async with self._session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise
            finally:
                await session.close()

    async def close(self) -> None:
        """Dispose the engine and close all connections."""
        if self._engine is not None:
            await self._engine.dispose()
            self._engine = None
            self._session_factory = None


# Global instance for dependency injection
database_client = DatabaseClient()
