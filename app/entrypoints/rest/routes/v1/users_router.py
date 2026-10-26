from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.business_logic.audit import AuditService
from app.business_logic.services.users import UsersService
from app.entrypoints.rest.dependencies import get_db, require_admin
from app.entrypoints.rest.routes.v1.schemas import (
    UserCreateRequest,
    UserResponse,
    UserUpdateRequest,
)
from app.models.identity import Identity
from app.repositories.users import UsersRepository

router = APIRouter(tags=["users"])


@router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def create_user(
    request: UserCreateRequest,
    db: AsyncSession = Depends(get_db),
    identity: Identity = Depends(require_admin),
) -> UserResponse:
    """Create a user (admin only)."""
    try:
        user = await UsersService(UsersRepository(db)).create_user(
            request.username,
            request.password,
            is_admin=request.is_admin,
            policies=request.policies,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
        ) from exc

    await AuditService(db).log(
        identity, "user_create", f"/sys/users/{user.username}", status_code=201
    )
    return UserResponse.model_validate(user)


@router.get("", response_model=list[UserResponse])
async def list_users(
    db: AsyncSession = Depends(get_db),
    identity: Identity = Depends(require_admin),
) -> list[UserResponse]:
    """List all users (admin only)."""
    users = await UsersService(UsersRepository(db)).list_users()
    return [UserResponse.model_validate(u) for u in users]


@router.get("/{username}", response_model=UserResponse)
async def get_user(
    username: str,
    db: AsyncSession = Depends(get_db),
    identity: Identity = Depends(require_admin),
) -> UserResponse:
    """Get a user by username (admin only)."""
    user = await UsersService(UsersRepository(db)).get_user(username)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="User not found"
        )
    return UserResponse.model_validate(user)


@router.put("/{username}", response_model=UserResponse)
async def update_user(
    username: str,
    request: UserUpdateRequest,
    db: AsyncSession = Depends(get_db),
    identity: Identity = Depends(require_admin),
) -> UserResponse:
    """Update a user's admin flag, active flag or policies (admin only)."""
    user = await UsersService(UsersRepository(db)).update_user(
        username,
        is_admin=request.is_admin,
        is_active=request.is_active,
        policies=request.policies,
    )
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="User not found"
        )

    await AuditService(db).log(
        identity, "user_update", f"/sys/users/{username}", status_code=200
    )
    return UserResponse.model_validate(user)


@router.delete("/{username}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(
    username: str,
    db: AsyncSession = Depends(get_db),
    identity: Identity = Depends(require_admin),
) -> None:
    """Delete a user by username (admin only)."""
    deleted = await UsersService(UsersRepository(db)).delete_user(username)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="User not found"
        )

    await AuditService(db).log(
        identity, "user_delete", f"/sys/users/{username}", status_code=204
    )
