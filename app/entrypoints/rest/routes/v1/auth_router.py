from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.business_logic.audit import AuditService
from app.business_logic.auth import AuthService
from app.business_logic.services.users import UsersService
from app.entrypoints.rest.dependencies import get_db
from app.entrypoints.rest.routes.v1.schemas import (
    AppRoleLoginRequest,
    LoginRequest,
    RegisterRequest,
    TokenResponse,
)
from app.models.identity import Identity
from app.repositories.users import UsersRepository

router = APIRouter(tags=["auth"])


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(
    request: RegisterRequest, db: AsyncSession = Depends(get_db)
) -> dict:
    """Register a new user (self-registration, non-admin)."""
    try:
        user = await UsersService(UsersRepository(db)).create_user(
            request.username, request.password
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
        ) from exc

    await AuditService(db).log(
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
        token, ttl = await AuthService(db).login(request.username, request.password)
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
        token, ttl = await AuthService(db).approle_login(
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
