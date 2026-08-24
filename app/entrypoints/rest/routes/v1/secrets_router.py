from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.business_logic.secrets import SecretService
from app.entrypoints.rest.dependencies import get_current_user, get_db, get_secret_service
from app.entrypoints.rest.routes.v1.schemas import (
    SecretCreateRequest,
    SecretListItem,
    SecretListResponse,
    SecretResponse,
)
from app.repositories.entities.tables import User

router = APIRouter(prefix="/secrets", tags=["secrets"])


@router.post("/{path:path}", response_model=SecretResponse, status_code=status.HTTP_201_CREATED)
async def create_secret(
    path: str,
    request: SecretCreateRequest,
    user: User = Depends(get_current_user),
    secret_service: SecretService = Depends(get_secret_service),
) -> SecretResponse:
    """Create or update a secret at the given path."""
    try:
        secret = await secret_service.create_secret(
            path=path,
            data=request.data,
            user=user,
            ttl=request.ttl,
        )
    except PermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc

    return SecretResponse(
        path=secret.path,
        data=SecretResponse.mask_data(request.data),
        created_at=secret.created_at,
        updated_at=secret.updated_at,
        version=0,
    )


@router.get("/{path:path}", response_model=SecretResponse)
async def get_secret(
    path: str,
    version: int | None = Query(default=None),
    user: User = Depends(get_current_user),
    secret_service: SecretService = Depends(get_secret_service),
) -> SecretResponse:
    """Retrieve a secret at the given path."""
    try:
        data = await secret_service.get_secret(path, user, version)
    except PermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    # Fetch metadata for the response
    secret_info = await secret_service.get_secret_info(path)
    return SecretResponse(
        path=path,
        data=SecretResponse.mask_data(data),
        created_at=secret_info.created_at if secret_info else None,
        updated_at=secret_info.updated_at if secret_info else None,
        version=version or 0,
    )


@router.delete("/{path:path}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_secret(
    path: str,
    user: User = Depends(get_current_user),
    secret_service: SecretService = Depends(get_secret_service),
) -> None:
    """Delete a secret at the given path."""
    try:
        await secret_service.delete_secret(path, user)
    except PermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.get("", response_model=SecretListResponse)
async def list_secrets(
    prefix: str = Query(default=""),
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    secret_service: SecretService = Depends(get_secret_service),
) -> SecretListResponse:
    """List secrets with optional prefix filter."""
    secrets, total = await secret_service.list_secrets(prefix, user, limit, offset)

    items = [
        SecretListItem(
            path=s.path,
            created_at=s.created_at,
            updated_at=s.updated_at,
        )
        for s in secrets
    ]

    return SecretListResponse(items=items, total=total, limit=limit, offset=offset)
