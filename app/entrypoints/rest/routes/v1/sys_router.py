import hmac

from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.business_logic.seal import seal_state
from app.config.config import app_config
from app.entrypoints.rest.dependencies import get_db, get_seal_service, require_admin
from app.entrypoints.rest.rate_limit import unseal_limiter
from app.entrypoints.rest.schemas import InitResponse, UnsealRequest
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
async def init(
    db: AsyncSession = Depends(get_db),
    x_init_token: str | None = Header(default=None, alias="X-Init-Token"),
) -> InitResponse:
    """Initialize the vault, returning the master key and root token once."""
    if app_config.INIT_TOKEN:
        if not x_init_token or not hmac.compare_digest(
            x_init_token, app_config.INIT_TOKEN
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
    return InitResponse(**result)


@router.post("/unseal")
async def unseal(
    request: UnsealRequest,
    db: AsyncSession = Depends(get_db),
    _: None = Depends(unseal_limiter),
) -> dict:
    """Unseal the vault with the master key."""
    try:
        return await get_seal_service(db).unseal(request.key)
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
    return await get_seal_service(db).seal()
