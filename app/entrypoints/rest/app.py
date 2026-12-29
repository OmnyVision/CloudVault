from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.config.config import app_config
from app.const import PROJECT_NAME
from app.entrypoints.rest.middleware.logging import LoggingMiddleware
from app.entrypoints.rest.middleware.seal import SealMiddleware
from app.entrypoints.rest.routes.v1.approle_router import router as approle_router
from app.entrypoints.rest.routes.v1.audit_router import router as audit_router
from app.entrypoints.rest.routes.v1.auth_router import router as auth_router
from app.entrypoints.rest.routes.v1.policies_router import router as policies_router
from app.entrypoints.rest.routes.v1.secrets_router import router as secrets_router
from app.entrypoints.rest.routes.v1.sys_router import router as sys_router
from app.entrypoints.rest.routes.v1.users_router import router as users_router
from app.repositories.database import database_client


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None]:
    try:
        yield
    finally:
        await database_client.close()


async def invalid_request(_request: Request, _exc: Exception) -> JSONResponse:
    return JSONResponse({"detail": "Invalid request"}, 422)


def create_app() -> FastAPI:
    app = FastAPI(
        version=app_config.TAG_VERSION,
        title=PROJECT_NAME,
        lifespan=lifespan,
        description=f"TAG={app_config.TAG_VERSION}",
        docs_url="/docs",
        redoc_url="/redoc",
    )

    app.add_exception_handler(RequestValidationError, invalid_request)

    # Logging middleware
    app.add_middleware(LoggingMiddleware)

    # Seal middleware (outermost: blocks sealed requests first)
    app.add_middleware(SealMiddleware)

    # Routers
    app.include_router(sys_router, prefix="/sys")
    app.include_router(auth_router, prefix="/auth")
    app.include_router(secrets_router, prefix="/secret")
    app.include_router(policies_router, prefix="/sys/policies")
    app.include_router(approle_router, prefix="/sys/approle")
    app.include_router(users_router, prefix="/sys/users")
    app.include_router(audit_router, prefix="/sys/audit")

    return app
