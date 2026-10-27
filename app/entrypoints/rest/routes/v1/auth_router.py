from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.entrypoints.rest.dependencies import (
    get_audit_service,
    get_auth_service,
    get_db,
    get_users_service,
)
from app.entrypoints.rest.routes.v1.schemas import (
    AppRoleLoginRequest,
    LoginRequest,
    RegisterRequest,
    TokenResponse,
)
from app.models.identity import Identity

router = APIRouter(tags=["auth"])


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(
    request: RegisterRequest, db: AsyncSession = Depends(get_db)
) -> dict:
    """Register a new user (self-registration, non-admin)."""
    try:
        user = await get_users_service(db).create_user(
            request.username, request.password
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
        ) from exc

    await get_audit_service(db).log(
        Identity(kind="user", subject=f"user:{user.id}", user_id=user.id),
        "user_register",
        "/auth/register",
        status_code=201,
    )
    return {"id": user.id, "username": user.username, "created_at": user.created_at}


@router.post("/login", response_model=TokenResponse)
async def login(
    request: LoginRequest, db: AsyncSession = Depends(get_db)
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
    db: AsyncSession = Depends(get_db),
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
async def logout() -> dict:
    """Logout endpoint (client should discard the token)."""
    return {"detail": "Successfully logged out"}
