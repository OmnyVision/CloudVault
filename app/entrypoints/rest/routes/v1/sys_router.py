import hmac
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.business_logic.seal import seal_state
from app.config.config import app_config
from app.entrypoints.rest.dependencies import get_db, get_seal_service, require_admin
from app.entrypoints.rest.rate_limit import unseal_limiter
from app.entrypoints.rest.schemas import InitResponse, UnsealRequest
from app.models.identity import Identity

router = APIRouter(tags=["sys"])
DbDep = Annotated[AsyncSession, Depends(get_db)]
UnsealLimiterDep = Annotated[None, Depends(unseal_limiter)]
RequireAdminDep = Annotated[Identity, Depends(require_admin)]


@router.get("/health")
async def health() -> dict[str, object]:
    """Health check including seal state."""
    return {
        "status": "healthy",
        "sealed": seal_state.sealed,
        "initialized": seal_state.initialized,
    }


@router.post("/init", response_model=InitResponse, status_code=status.HTTP_201_CREATED)
async def init(
    db: DbDep,
    x_init_token: Annotated[str | None, Header(alias="X-Init-Token")] = None,
) -> InitResponse:
    """Initialize the vault, returning the master key and root token once."""
    if (
        not app_config.INIT_TOKEN
        or not x_init_token
        or not hmac.compare_digest(
            x_init_token.encode(), app_config.INIT_TOKEN.encode()
        )
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid init token",
        )

    try:
        result = await get_seal_service(db).init()
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
        ) from exc
    return InitResponse.model_validate(result)


@router.post("/unseal")
async def unseal(
    request: UnsealRequest,
    db: DbDep,
    _: UnsealLimiterDep,
) -> dict[str, object]:
    """Unseal the vault with the master key."""
    try:
        return await get_seal_service(db).unseal(request.key)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
        ) from exc


@router.post("/seal")
async def seal(
    db: DbDep,
    _identity: RequireAdminDep,
) -> dict[str, object]:
    """Seal the vault (admin only)."""
    return await get_seal_service(db).seal()
