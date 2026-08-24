from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.business_logic.auth import AuthService
from app.entrypoints.rest.dependencies import get_db
from app.entrypoints.rest.routes.v1.schemas import LoginRequest, LoginResponse

router = APIRouter(tags=["auth"])


@router.post("/login", response_model=LoginResponse)
async def login(
    request: LoginRequest,
    db: AsyncSession = Depends(get_db),
) -> LoginResponse:
    """Authenticate a user and return a JWT access token."""
    auth_service = AuthService(db)
    try:
        token = await auth_service.login(request.username, request.password)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    return LoginResponse(access_token=token)


@router.post("/logout")
async def logout() -> dict:
    """Logout endpoint (client should discard the token)."""
    return {"detail": "Successfully logged out"}
