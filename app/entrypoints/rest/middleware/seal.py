import asyncio
from typing import TYPE_CHECKING, override

from asyncpg import PostgresError
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

from app.business_logic.seal import SealService, seal_state
from app.repositories.database import database_client
from app.repositories.system_state import SystemStateRepository

if TYPE_CHECKING:
    from fastapi import Request, Response
    from starlette.types import ASGIApp

ALLOWED_WHEN_SEALED = {
    "/sys/health",
    "/sys/unseal",
    "/sys/init",
    "/docs",
    "/redoc",
    "/openapi.json",
}


class SealMiddleware(BaseHTTPMiddleware):
    """Check readiness and serialize transitions of the process-local key."""

    def __init__(self, app: ASGIApp) -> None:
        """Keep transition state local to the application."""
        super().__init__(app)
        self.lock = asyncio.Lock()

    @override
    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        """Return a retryable failure if persisted state cannot be verified."""
        try:
            path = request.url.path
            if (
                not seal_state.loaded
                or path in ALLOWED_WHEN_SEALED
                or path == "/sys/seal"
            ):
                async with self.lock:
                    if not seal_state.loaded or path == "/sys/health":
                        async with database_client.get_session() as db:
                            if seal_state.loaded:
                                _ = await db.execute(select(1))
                            else:
                                await SealService(
                                    SystemStateRepository(db)
                                ).ensure_loaded()
                    if path in ALLOWED_WHEN_SEALED or path == "/sys/seal":
                        if path == "/sys/seal" and seal_state.sealed:
                            return JSONResponse({"sealed": True}, 503)
                        return await call_next(request)
            if seal_state.sealed:
                return JSONResponse({"sealed": True}, 503)
            return await call_next(request)
        except IntegrityError:
            return JSONResponse({"detail": "Conflict"}, 409)
        except SQLAlchemyError, PostgresError, OSError:
            return JSONResponse({"detail": "Database unavailable"}, 503)
