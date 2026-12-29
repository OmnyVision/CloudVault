from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.business_logic.policies import PolicyService
from app.entrypoints.rest.dependencies import get_policy_service, require_admin
from app.entrypoints.rest.schemas import (
    PolicyCreateRequest,
    PolicyResponse,
    PolicyUpdateRequest,
)
from app.models.identity import Identity

router = APIRouter(tags=["policies"])
RequireAdminDep = Annotated[Identity, Depends(require_admin)]
PolicyServiceDep = Annotated[PolicyService, Depends(get_policy_service)]


@router.post("", response_model=PolicyResponse, status_code=status.HTTP_201_CREATED)
async def create_policy(
    request: PolicyCreateRequest,
    _identity: RequireAdminDep,
    policy_service: PolicyServiceDep,
) -> PolicyResponse:
    """Create a new named policy (admin only)."""
    rules = [rule.model_dump() for rule in request.rules]
    policy = await policy_service.create_policy(request.name, rules)
    return PolicyResponse.model_validate(policy, from_attributes=True)


@router.get("", response_model=list[PolicyResponse])
async def list_policies(
    _identity: RequireAdminDep,
    policy_service: PolicyServiceDep,
) -> list[PolicyResponse]:
    """List all policies (admin only)."""
    policies = await policy_service.list_policies()
    return [PolicyResponse.model_validate(p, from_attributes=True) for p in policies]


@router.put("/{name}", response_model=PolicyResponse)
async def update_policy(
    name: str,
    request: PolicyUpdateRequest,
    _identity: RequireAdminDep,
    policy_service: PolicyServiceDep,
) -> PolicyResponse:
    """Update a policy's rules (admin only)."""
    rules = [rule.model_dump() for rule in request.rules]
    policy = await policy_service.update_policy(name, rules)
    if not policy:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Policy not found"
        )
    return PolicyResponse.model_validate(policy, from_attributes=True)


@router.get("/{name}", response_model=PolicyResponse)
async def get_policy(
    name: str,
    _identity: RequireAdminDep,
    policy_service: PolicyServiceDep,
) -> PolicyResponse:
    """Get a policy by name (admin only)."""
    policy = await policy_service.get_policy(name)
    if not policy:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Policy not found"
        )
    return PolicyResponse.model_validate(policy, from_attributes=True)


@router.delete("/{name}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_policy(
    name: str,
    _identity: RequireAdminDep,
    policy_service: PolicyServiceDep,
) -> None:
    """Delete a policy by name (admin only)."""
    deleted = await policy_service.delete_policy(name)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Policy not found"
        )
