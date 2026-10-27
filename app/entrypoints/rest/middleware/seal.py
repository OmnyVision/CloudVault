from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.business_logic.seal import seal_state
from app.repositories.system_state import SystemStateRepository

ALLOWED_WHEN_SEALED = {
    "/sys/health",
    "/sys/unseal",
    "/sys/init",
    "/docs",
    "/redoc",
    "/openapi.json",
    # UI bootstrap pages (init/unseal/login must work while sealed)
    "/ui",
    "/ui/status",
    "/ui/init",
    "/ui/unseal",
    "/ui/login",
    "/ui/login-token",
    "/ui/logout",
}


class SealMiddleware(BaseHTTPMiddleware):
    """Block all requests except health/unseal/init while the vault is sealed."""

    async def dispatch(self, request: Request, call_next) -> Response:
        if not seal_state.loaded:
            await self._ensure_loaded(request)

        if seal_state.sealed and request.url.path not in ALLOWED_WHEN_SEALED:
            return JSONResponse(status_code=503, content={"sealed": True})

        return await call_next(request)

    async def _ensure_loaded(self, request: Request) -> None:
        client = getattr(request.app.state, "database_client", None)
        if client is None:
            return
        try:
            async for session in client.get_session():
                await SealService(SystemStateRepository(session)).ensure_loaded()
                break
        except Exception:
            # If the DB is unavailable, keep the vault sealed.
            return
