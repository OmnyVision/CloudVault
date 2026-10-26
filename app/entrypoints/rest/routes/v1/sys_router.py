from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.business_logic.seal import SealService, seal_state
from app.entrypoints.rest.dependencies import get_db, require_admin
from app.entrypoints.rest.routes.v1.schemas import InitResponse, UnsealRequest
from app.models.identity import Identity

router = APIRouter(tags=["sys"])


@router.get("/health")
async def health() -> dict:
    """Health check including seal state."""
    return {
        "status": "healthy",
        "sealed": seal_state.sealed,
        "initialized": seal_state.initialized,
    }


@router.post("/init", response_model=InitResponse, status_code=status.HTTP_201_CREATED)
async def init(db: AsyncSession = Depends(get_db)) -> InitResponse:
    """Initialize the vault, returning the master key and root token once."""
    try:
        result = await SealService(db).init()
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
        ) from exc
    return InitResponse(**result)


@router.post("/unseal")
async def unseal(request: UnsealRequest, db: AsyncSession = Depends(get_db)) -> dict:
    """Unseal the vault with the master key."""
    try:
        return await SealService(db).unseal(request.key)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
        ) from exc


@router.post("/seal")
async def seal(
    db: AsyncSession = Depends(get_db),
    identity: Identity = Depends(require_admin),
) -> dict:
    """Seal the vault (admin only)."""
    return await SealService(db).seal()
