"""HU-29: consulta de la bitácora inmutable de auditoría (solo lectura)."""
from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import AuditLog, User
from ..schemas import iso
from ..security import require_roles

router = APIRouter(prefix="/api/audit", tags=["Auditoría"])


def audit_out(a: AuditLog) -> dict:
    return {
        "id": a.id,
        "createdAt": iso(a.created_at),
        "userEmail": a.user_email,
        "userRole": a.user_role,
        "action": a.action,
        "entityType": a.entity_type,
        "entityId": a.entity_id,
        "ipAddress": a.ip_address,
        "details": a.details,
    }


@router.get("")
def list_audit(
    action: str | None = None,
    user: str | None = Query(default=None, description="Correo (contiene)"),
    since: datetime | None = None,
    until: datetime | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    _: User = Depends(require_roles("Administrador")),
    db: Session = Depends(get_db),
):
    stmt = select(AuditLog).order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(limit)
    if action:
        stmt = stmt.where(AuditLog.action == action)
    if user:
        stmt = stmt.where(AuditLog.user_email.ilike(f"%{user}%"))
    if since:
        stmt = stmt.where(AuditLog.created_at >= since)
    if until:
        stmt = stmt.where(AuditLog.created_at <= until)
    return {"items": [audit_out(a) for a in db.scalars(stmt).all()], "immutable": True}
