from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status

from app.business_logic.secrets import SecretService
from app.entrypoints.rest.dependencies import get_current_identity, get_secret_service
from app.entrypoints.rest.schemas import (
    SecretEntriesResponse,
    SecretListResponse,
    SecretReadResponse,
    SecretVersionsResponse,
    SecretWriteRequest,
    SecretWriteResponse,
)
from app.models.identity import Identity

router = APIRouter(tags=["secrets"])
CurrentIdentityDep = Annotated[Identity, Depends(get_current_identity)]
SecretServiceDep = Annotated[SecretService, Depends(get_secret_service)]


@router.post(
    "/data/{path:path}",
    response_model=SecretWriteResponse,
    status_code=status.HTTP_201_CREATED,
)
async def write_secret(
    path: Annotated[str, Path(min_length=1, max_length=500)],
    request: SecretWriteRequest,
    identity: CurrentIdentityDep,
    secret_service: SecretServiceDep,
) -> SecretWriteResponse:
    """Create or update a secret at the given path."""
    try:
        secret, version = await secret_service.write_secret(
            path, request.data, identity, request.ttl
        )
    except PermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)
        ) from exc

    return SecretWriteResponse(path=path, version=version, created_at=secret.updated_at)


@router.get("/data/{path:path}", response_model=SecretReadResponse)
async def read_secret(
    path: Annotated[str, Path(min_length=1, max_length=500)],
    identity: CurrentIdentityDep,
    secret_service: SecretServiceDep,
    version: Annotated[int | None, Query()] = None,
) -> SecretReadResponse:
    """Read a secret (latest or specific version)."""
    try:
        result = await secret_service.read_secret(path, identity, version)
    except PermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        ) from exc

    return SecretReadResponse.model_validate(result)


@router.delete("/data/{path:path}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_secret(
    path: Annotated[str, Path(min_length=1, max_length=500)],
    identity: CurrentIdentityDep,
    secret_service: SecretServiceDep,
) -> None:
    """Soft-delete the current version of a secret."""
    try:
        await secret_service.delete_secret(path, identity)
    except PermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        ) from exc


@router.post("/undelete/{path:path}")
async def undelete_secret(
    path: Annotated[str, Path(min_length=1, max_length=500)],
    identity: CurrentIdentityDep,
    secret_service: SecretServiceDep,
    version: Annotated[int | None, Query()] = None,
) -> dict[str, object]:
    """Restore a soft-deleted secret version."""
    try:
        await secret_service.undelete_secret(path, identity, version)
    except PermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        ) from exc

    return {"path": path, "restored": True}


@router.get("/versions/{path:path}", response_model=SecretVersionsResponse)
async def list_versions(
    path: Annotated[str, Path(min_length=1, max_length=500)],
    identity: CurrentIdentityDep,
    secret_service: SecretServiceDep,
) -> SecretVersionsResponse:
    """List all versions of a secret with their metadata."""
    try:
        result = await secret_service.list_versions(path, identity)
    except PermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        ) from exc

    return SecretVersionsResponse.model_validate(result)


@router.get("/list", response_model=SecretEntriesResponse)
async def list_secret_entries(
    identity: CurrentIdentityDep,
    secret_service: SecretServiceDep,
    prefix: Annotated[str, Query()] = "",
) -> SecretEntriesResponse:
    """List readable secrets (with metadata) filtered by prefix."""
    entries = await secret_service.list_secret_entries(prefix, identity)
    return SecretEntriesResponse.model_validate({"items": entries})


@router.get("/metadata/{path:path}", response_model=SecretListResponse)
async def list_secrets(
    path: Annotated[str, Path(min_length=1, max_length=500)],
    identity: CurrentIdentityDep,
    secret_service: SecretServiceDep,
) -> SecretListResponse:
    """List immediate child keys under a prefix."""
    try:
        keys = await secret_service.list_secrets(path, identity)
    except PermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)
        ) from exc

    return SecretListResponse(keys=keys)
