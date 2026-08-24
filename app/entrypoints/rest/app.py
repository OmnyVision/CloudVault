from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config.config import app_config
from app.const import PROJECT_NAME
from app.entrypoints.rest.middleware.logging import LoggingMiddleware
from app.entrypoints.rest.routes.v1.auth_router import router as auth_router
from app.entrypoints.rest.routes.v1.health_router import router as health_router
from app.entrypoints.rest.routes.v1.policies_router import router as policies_router
from app.entrypoints.rest.routes.v1.secrets_router import router as secrets_router


def create_app() -> FastAPI:
    app = FastAPI(
        title=PROJECT_NAME,
        description=f"TAG={app_config.TAG_VERSION}",
        docs_url=None,
        redoc_url=None,
    )

    # CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Logging middleware
    app.add_middleware(LoggingMiddleware)

    # Routers
    app.include_router(auth_router, prefix="/api/v1/auth")
    app.include_router(secrets_router, prefix="/api/v1")
    app.include_router(policies_router, prefix="/api/v1")
    app.include_router(health_router, prefix="/api/v1")

    return app
