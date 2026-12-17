"""HU-26: abrir, actualizar y cerrar incidentes manteniendo una bitácora cronológica."""
from typing import Literal

from fastapi import APIRouter, Depends, Query, Request
from pydantic import Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import record
from ..db import get_db
from ..models import Incident, IncidentEntry, User, Zone, utcnow
from ..schemas import CamelModel
from ..security import COMMAND, STAFF, ApiError, require_roles
from ..serializers import incident_out
from ..services.alerts import open_incident

router = APIRouter(prefix="/api/incidents", tags=["Incidentes"])
staff = require_roles(*STAFF)
command = require_roles(*COMMAND)
field_team = require_roles("Administrador", "Coordinador", "Brigadista", "Rescatista")


class IncidentCreate(CamelModel):
    title: str = Field(min_length=5, max_length=160)
    zone_code: str | None = None
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    severity: Literal["Baja", "Media", "Alta", "Crítica"]


# HU-26: secuencia del flujo de la emergencia (se permite volver a "En atención" si el fuego se reactiva)
NEXT_STATUS = {
    "Confirmado": ("En atención",),
    "En atención": ("Controlado",),
    "Controlado": ("Liquidado", "En atención"),
    "Liquidado": ("En atención",),
}


class StatusUpdate(CamelModel):
    status: Literal["En atención", "Controlado", "Liquidado"]
    note: str = Field(min_length=5, max_length=1000)


class Note(CamelModel):
    message: str = Field(min_length=3, max_length=1000)


class Close(CamelModel):
    summary: str = Field(min_length=10, max_length=2000)


def _get(db: Session, incident_id: int) -> Incident:
    incident = db.get(Incident, incident_id)
    if not incident:
        raise ApiError(404, "Incidente no encontrado.")
    return incident


def _entry(db: Session, incident: Incident, user: User, kind: str, message: str) -> None:
    db.add(IncidentEntry(incident_id=incident.id, author_id=user.id, author_name=user.full_name,
                         entry_type=kind, message=message))


@router.get("")
def list_incidents(
    status: Literal["Confirmado", "En atención", "Controlado", "Liquidado", "Cerrado"] | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    _: User = Depends(staff),
    db: Session = Depends(get_db),
):
    stmt = select(Incident).order_by(Incident.opened_at.desc()).limit(limit)
    if status:
        stmt = stmt.where(Incident.status == status)
    return {"items": [incident_out(i) for i in db.scalars(stmt).unique().all()]}


@router.get("/{incident_id}")
def get_incident(incident_id: int, _: User = Depends(staff), db: Session = Depends(get_db)):
    return {"item": incident_out(_get(db, incident_id), with_entries=True)}


@router.post("", status_code=201)
def create_incident(body: IncidentCreate, request: Request, user: User = Depends(command), db: Session = Depends(get_db)):
    zone = body.zone_code.strip().upper() if body.zone_code else None
    if zone and not db.get(Zone, zone):
        raise ApiError(400, f"La zona {zone} no existe.")
    incident = open_incident(db, user, title=body.title.strip(), zone_code=zone, latitude=body.latitude,
                             longitude=body.longitude, severity=body.severity, request=request)
    db.commit()
    db.refresh(incident)
    return {"item": incident_out(incident, with_entries=True)}


@router.post("/{incident_id}/status")
def change_status(incident_id: int, body: StatusUpdate, request: Request,
                  user: User = Depends(command), db: Session = Depends(get_db)):
    incident = _get(db, incident_id)
    if incident.status == "Cerrado":
        raise ApiError(409, "El incidente está cerrado y no admite cambios.")
    previous = incident.status
    if body.status not in NEXT_STATUS.get(previous, ()):
        allowed = ", ".join(NEXT_STATUS.get(previous, ())) or "ninguno"
        raise ApiError(409, f'No se puede pasar de "{previous}" a "{body.status}". Siguiente estado permitido: {allowed}.')
    incident.status = body.status
    _entry(db, incident, user, "ESTADO", f"Estado: {previous} → {body.status}. {body.note.strip()}")
    record(db, user, "INCIDENT_STATUS_CHANGED", "incident", incident.id,
           {"code": incident.code, "from": previous, "to": body.status}, request)
    db.commit()
    db.refresh(incident)
    return {"item": incident_out(incident, with_entries=True)}


@router.post("/{incident_id}/entries", status_code=201)
def add_note(incident_id: int, body: Note, request: Request,
             user: User = Depends(field_team), db: Session = Depends(get_db)):
    incident = _get(db, incident_id)
    if incident.status == "Cerrado":
        raise ApiError(409, "El incidente está cerrado y no admite nuevas entradas.")
    _entry(db, incident, user, "NOTA", body.message.strip())
    record(db, user, "INCIDENT_NOTE_ADDED", "incident", incident.id, {"code": incident.code}, request)
    db.commit()
    db.refresh(incident)
    return {"item": incident_out(incident, with_entries=True)}


@router.post("/{incident_id}/close")
def close_incident(incident_id: int, body: Close, request: Request,
                   user: User = Depends(command), db: Session = Depends(get_db)):
    incident = _get(db, incident_id)
    if incident.status == "Cerrado":
        raise ApiError(409, "El incidente ya está cerrado.")
    if incident.status != "Liquidado":
        raise ApiError(409, 'Antes de cerrar, el incidente debe estar en estado "Liquidado".')
    incident.status = "Cerrado"
    incident.closed_at = utcnow()
    incident.closing_summary = body.summary.strip()
    _entry(db, incident, user, "CIERRE", f"Incidente cerrado. {incident.closing_summary}")
    record(db, user, "INCIDENT_CLOSED", "incident", incident.id, {"code": incident.code}, request)
    db.commit()
    db.refresh(incident)
    return {"item": incident_out(incident, with_entries=True)}
