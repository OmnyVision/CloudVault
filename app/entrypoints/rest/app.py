from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.business_logic.database import database_client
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
from app.entrypoints.web.routes import router as web_router


def create_app() -> FastAPI:
    app = FastAPI(
        title=PROJECT_NAME,
        description=f"TAG={app_config.TAG_VERSION}",
        docs_url="/docs",
        redoc_url="/redoc",
        root_path=app_config.ROOT_PATH or "",
    )

    app.state.database_client = database_client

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
    app.include_router(web_router)

    return app
