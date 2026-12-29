from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.entrypoints.rest.dependencies import get_audit_service, get_db, require_admin
from app.entrypoints.rest.schemas import AuditLogResponse
from app.models.identity import Identity

router = APIRouter(tags=["audit"])
DbDep = Annotated[AsyncSession, Depends(get_db)]
RequireAdminDep = Annotated[Identity, Depends(require_admin)]


@router.get("", response_model=list[AuditLogResponse])
async def list_audit(
    db: DbDep,
    _identity: RequireAdminDep,
    limit: Annotated[int, Query(ge=1, le=1000)] = 200,
) -> list[AuditLogResponse]:
    """List the most recent audit log entries (admin only)."""
    logs = await get_audit_service(db).list_logs(limit)
    return [AuditLogResponse.model_validate(log) for log in logs]
