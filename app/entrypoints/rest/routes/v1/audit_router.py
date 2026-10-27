from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.business_logic.audit import AuditService
from app.entrypoints.rest.dependencies import get_db, require_admin
from app.entrypoints.rest.routes.v1.schemas import AuditLogResponse
from app.models.identity import Identity

router = APIRouter(tags=["audit"])


@router.get("", response_model=list[AuditLogResponse])
async def list_audit(
    limit: int = Query(default=200, ge=1, le=1000),
    db: AsyncSession = Depends(get_db),
    identity: Identity = Depends(require_admin),
) -> list[AuditLogResponse]:
    """List the most recent audit log entries (admin only)."""
    logs = await AuditService(db).list_logs(limit)
    return [AuditLogResponse.model_validate(log) for log in logs]
