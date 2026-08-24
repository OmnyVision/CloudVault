from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.business_logic.policies import PolicyService
from app.entrypoints.rest.dependencies import get_current_user, get_db, get_policy_service
from app.entrypoints.rest.routes.v1.schemas import PolicyCreateRequest, PolicyResponse
from app.repositories.entities.tables import User

router = APIRouter(prefix="/policies", tags=["policies"])


@router.post("", response_model=PolicyResponse, status_code=status.HTTP_201_CREATED)
async def create_policy(
    request: PolicyCreateRequest,
    user: User = Depends(get_current_user),
    policy_service: PolicyService = Depends(get_policy_service),
) -> PolicyResponse:
    """Create a new access policy."""
    policy = await policy_service.create_policy(
        user_id=user.id,
        path=request.path,
        permissions=request.permissions,
    )
    return PolicyResponse(id=policy.id, path=policy.path, permissions=policy.permissions)


@router.get("", response_model=list[PolicyResponse])
async def list_policies(
    user: User = Depends(get_current_user),
    policy_service: PolicyService = Depends(get_policy_service),
) -> list[PolicyResponse]:
    """List all policies for the current user."""
    policies = await policy_service.get_policies(user.id)
    return [
        PolicyResponse(id=p.id, path=p.path, permissions=p.permissions)
        for p in policies
    ]


@router.delete("/{policy_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_policy(
    policy_id: int,
    user: User = Depends(get_current_user),
    policy_service: PolicyService = Depends(get_policy_service),
) -> None:
    """Delete a policy by ID."""
    deleted = await policy_service.delete_policy(policy_id, user.id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Policy not found",
        )
