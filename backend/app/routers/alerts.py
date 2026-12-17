"""HU-07 (centro de alertas), HU-08 (reporte manual con foto) y HU-09 (confirmar o descartar con motivo)."""
import base64
import binascii
import re
from typing import Literal

from fastapi import APIRouter, Depends, Query, Request
from pydantic import Field
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..audit import record
from ..crypto import encrypt
from ..db import get_db
from ..models import Alert, User, Zone, utcnow
from ..schemas import CamelModel
from ..security import COMMAND, STAFF, ApiError, require_roles
from ..serializers import alert_out, incident_out
from ..services.alerts import assign_code, open_incident
from ..services.geo import distance_km

router = APIRouter(prefix="/api/alerts", tags=["Alertas"])
staff = require_roles(*STAFF)
reporters = require_roles("Administrador", "Coordinador", "Brigadista", "Rescatista", "Ciudadano")
command = require_roles(*COMMAND)

MAX_PHOTO_BYTES = 2 * 1024 * 1024
NEAREST_ZONE_KM = 15
PHOTO_RE = re.compile(r"^data:(image/(?:jpeg|png|webp));base64,([A-Za-z0-9+/=\s]+)$")


class ManualReport(CamelModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    description: str = Field(min_length=10, max_length=1000)
    severity: Literal["Baja", "Media", "Alta", "Crítica"] = "Media"
    photo: str | None = None


class Review(CamelModel):
    reason: str = Field(min_length=10, max_length=1000)
    open_incident: bool = True


def _validate_photo(photo: str | None) -> str | None:
    if not photo:
        return None
    match = PHOTO_RE.match(photo)
    if not match:
        raise ApiError(400, "La fotografía debe ser una imagen JPEG, PNG o WEBP en formato data URL.")
    try:
        size = len(base64.b64decode(match.group(2), validate=False))
    except binascii.Error:
        raise ApiError(400, "La fotografía no es un base64 válido.")
    if size > MAX_PHOTO_BYTES:
        raise ApiError(413, "La fotografía supera el tamaño máximo de 2 MB.")
    return photo


def _nearest_zone(db: Session, lat: float, lng: float) -> str | None:
    best, best_km = None, NEAREST_ZONE_KM
    for zone in db.scalars(select(Zone)):
        km = distance_km(lat, lng, zone.latitude, zone.longitude)
        if km <= best_km:
            best, best_km = zone.code, km
    return best


@router.get("")
def list_alerts(
    status: Literal["Pendiente", "Confirmada", "Descartada"] | None = None,
    source: Literal["Automática", "Manual"] | None = None,
    severity: Literal["Baja", "Media", "Alta", "Crítica"] | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    _: User = Depends(staff),
    db: Session = Depends(get_db),
):
    stmt = select(Alert).order_by(Alert.detected_at.desc()).limit(limit)
    for column, value in ((Alert.status, status), (Alert.source, source), (Alert.severity, severity)):
        if value:
            stmt = stmt.where(column == value)
    return {"items": [alert_out(a) for a in db.scalars(stmt).unique().all()]}


@router.get("/{alert_id}")
def get_alert(alert_id: int, _: User = Depends(staff), db: Session = Depends(get_db)):
    alert = db.get(Alert, alert_id)
    if not alert:
        raise ApiError(404, "Alerta no encontrada.")
    return {"item": alert_out(alert, include_photo=True)}


@router.post("/manual", status_code=201)
def manual_report(body: ManualReport, request: Request, user: User = Depends(reporters), db: Session = Depends(get_db)):
    alert = Alert(
        source="Manual",
        zone_code=_nearest_zone(db, body.latitude, body.longitude),
        latitude=body.latitude,
        longitude=body.longitude,
        severity=body.severity,
        description=body.description.strip(),
        photo=encrypt(_validate_photo(body.photo)),
        reporter_id=user.id,
    )
    db.add(alert)
    db.flush()
    assign_code(alert, "ALT")
    record(db, user, "ALERT_MANUAL_REPORTED", "alert", alert.id,
           {"code": alert.code, "hasPhoto": bool(alert.photo)}, request)
    db.commit()
    db.refresh(alert)
    return {"item": alert_out(alert)}


def _review(decision: str, action: str):
    def handler(alert_id: int, body: Review, request: Request,
                user: User = Depends(command), db: Session = Depends(get_db)):
        # Actualización atómica: solo se revisa si sigue Pendiente (evita doble revisión).
        changed = db.execute(
            update(Alert)
            .where(Alert.id == alert_id, Alert.status == "Pendiente")
            .values(status=decision, reviewer_id=user.id, review_reason=body.reason.strip(), reviewed_at=utcnow())
        ).rowcount
        if not changed:
            exists = db.get(Alert, alert_id)
            db.rollback()
            if not exists:
                raise ApiError(404, "Alerta no encontrada.")
            raise ApiError(409, "La alerta ya fue revisada por otro usuario.")
        alert = db.get(Alert, alert_id)
        db.refresh(alert)
        incident = None
        if decision == "Confirmada" and body.open_incident:
            incident = open_incident(
                db, user, title=f"Incendio en {alert.zone.name if alert.zone else 'zona sin catalogar'}",
                zone_code=alert.zone_code, latitude=alert.latitude, longitude=alert.longitude,
                severity=alert.severity, origin=alert, request=request)
            alert.incident_id = incident.id
        record(db, user, action, "alert", alert.id,
               {"code": alert.code, "reason": alert.review_reason,
                "incident": incident.code if incident else None}, request)
        db.commit()
        db.refresh(alert)
        return {"alert": alert_out(alert), "incident": incident_out(incident) if incident else None}

    return handler


router.post("/{alert_id}/confirm")(_review("Confirmada", "ALERT_CONFIRMED"))
router.post("/{alert_id}/discard")(_review("Descartada", "ALERT_DISCARDED"))
