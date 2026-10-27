from fastapi import APIRouter, Depends, HTTPException, status

from app.business_logic.approle import AppRoleService
from app.entrypoints.rest.dependencies import get_approle_service, require_admin
from app.entrypoints.rest.routes.v1.schemas import (
    AppRoleCreateRequest,
    AppRoleCreateResponse,
    AppRoleResponse,
)
from app.models.identity import Identity

router = APIRouter(tags=["approle"])


@router.post(
    "", response_model=AppRoleCreateResponse, status_code=status.HTTP_201_CREATED
)
async def create_approle(
    request: AppRoleCreateRequest,
    identity: Identity = Depends(require_admin),
    approle_service: AppRoleService = Depends(get_approle_service),
) -> AppRoleCreateResponse:
    """Create an AppRole (admin only); secret_id is returned once."""
    role, secret_id = await approle_service.create_role(
        request.name,
        request.token_ttl,
        request.policies,
    )
    return AppRoleCreateResponse(
        name=role.name,
        role_id=role.role_id,
        secret_id=secret_id,
        token_ttl=role.token_ttl,
        policies=role.policies,
    )


@router.get("", response_model=list[AppRoleResponse])
async def list_approles(
    identity: Identity = Depends(require_admin),
    approle_service: AppRoleService = Depends(get_approle_service),
) -> list[AppRoleResponse]:
    """List all AppRoles (admin only)."""
    roles = await approle_service.list_roles()
    return [
        AppRoleResponse(
            name=r.name, role_id=r.role_id, token_ttl=r.token_ttl, policies=r.policies
        )
        for r in roles
    ]


@router.get("/{name}", response_model=AppRoleResponse)
async def get_approle(
    name: str,
    identity: Identity = Depends(require_admin),
    approle_service: AppRoleService = Depends(get_approle_service),
) -> AppRoleResponse:
    """Get an AppRole by name (admin only)."""
    role = await approle_service.get_role_by_name(name)
    if not role:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="AppRole not found"
        )
    return AppRoleResponse(
        name=role.name,
        role_id=role.role_id,
        token_ttl=role.token_ttl,
        policies=role.policies,
    )


@router.delete("/{name}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_approle(
    name: str,
    identity: Identity = Depends(require_admin),
    approle_service: AppRoleService = Depends(get_approle_service),
) -> None:
    """Delete an AppRole by name (admin only)."""
    deleted = await approle_service.delete_role(name)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="AppRole not found"
        )
