"""Resumen del monitoreo para el panel principal (alertas de HU-07, incidentes de HU-26, zonas de HU-13)."""
from datetime import timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Alert, Incident, Reading, Sensor, User, utcnow
from ..security import STAFF, require_roles
from ..serializers import alert_out
from .map import zone_risks

router = APIRouter(prefix="/api/dashboard", tags=["Tablero de control"])


def _count_by(db: Session, column, *where) -> dict:
    stmt = select(column, func.count()).group_by(column)
    for cond in where:
        stmt = stmt.where(cond)
    return {key: count for key, count in db.execute(stmt).all()}


@router.get("")
def dashboard(_: User = Depends(require_roles(*STAFF)), db: Session = Depends(get_db)):
    since = utcnow() - timedelta(hours=24)
    sensors = db.scalars(select(Sensor)).unique().all()
    return {
        "generatedAt": utcnow().isoformat(),
        "sensors": {
            "byStatus": _count_by(db, Sensor.status),
            "needsReview": sum(1 for s in sensors if s.needs_review),
            "total": len(sensors),
        },
        "readings24h": _count_by(db, Reading.quality, Reading.received_at >= since),
        "alerts": {
            "byStatus": _count_by(db, Alert.status),
            "pendingBySeverity": _count_by(db, Alert.severity, Alert.status == "Pendiente"),
            "last24h": db.scalar(select(func.count()).select_from(Alert).where(Alert.detected_at >= since)),
        },
        "incidents": {"byStatus": _count_by(db, Incident.status)},
        "zones": zone_risks(db),
        "latestAlerts": [alert_out(a) for a in db.scalars(
            select(Alert).order_by(Alert.detected_at.desc()).limit(5)).unique()],
    }
