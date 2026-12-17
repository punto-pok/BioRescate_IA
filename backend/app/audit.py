"""HU-29: registro de acciones críticas en la bitácora inmutable."""
from fastapi import Request
from sqlalchemy.orm import Session

from .models import AuditLog, User


def client_ip(request: Request | None) -> str | None:
    if request is None:
        return None
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else None


def record(
    db: Session,
    user: User | None,
    action: str,
    entity_type: str | None = None,
    entity_id: object = None,
    details: dict | None = None,
    request: Request | None = None,
) -> None:
    """Agrega el registro a la transacción actual (se guarda con el commit del cambio)."""
    db.add(
        AuditLog(
            user_id=user.id if user else None,
            user_email=user.email if user else None,
            user_role=user.role if user else "Sistema",
            action=action,
            entity_type=entity_type,
            entity_id=None if entity_id is None else str(entity_id),
            ip_address=client_ip(request),
            details=details or {},
        )
    )
