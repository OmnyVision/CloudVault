from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.entrypoints.rest.dependencies import get_auth_service, get_db
from app.entrypoints.rest.rate_limit import login_limiter
from app.entrypoints.rest.schemas import (
    AppRoleLoginRequest,
    LoginRequest,
    TokenResponse,
)

router = APIRouter(tags=["auth"])
DbDep = Annotated[AsyncSession, Depends(get_db)]
LoginLimiterDep = Annotated[None, Depends(login_limiter)]


@router.post("/login", response_model=TokenResponse)
async def login(
    request: LoginRequest,
    db: DbDep,
    _: LoginLimiterDep,
) -> TokenResponse:
    """Authenticate a user and return a JWT access token."""
    try:
        token, ttl = await get_auth_service(db).login(
            request.username, request.password
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    return TokenResponse(access_token=token, expires_in=ttl)


@router.post("/approle/login", response_model=TokenResponse)
async def approle_login(
    request: AppRoleLoginRequest,
    db: DbDep,
    _: LoginLimiterDep,
) -> TokenResponse:
    """Authenticate an AppRole and return a JWT access token."""
    try:
        token, ttl = await get_auth_service(db).approle_login(
            request.role_id, request.secret_id
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    return TokenResponse(access_token=token, expires_in=ttl)


@router.post("/logout")
async def logout() -> dict[str, Any]:
    """Logout endpoint (client should discard the token)."""
    return {"detail": "Successfully logged out"}
