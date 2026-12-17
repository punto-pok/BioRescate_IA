"""HU-01: registrar, editar y desactivar sensores. Consulta de lecturas (HU-02/HU-05)."""
import hashlib
import secrets
from typing import Literal

from fastapi import APIRouter, Depends, Query, Request
from pydantic import Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..audit import record
from ..db import get_db
from ..models import Reading, Sensor, User, Zone, utcnow
from ..schemas import CamelModel
from ..security import STAFF, ApiError, require_roles
from ..serializers import reading_out, sensor_out

router = APIRouter(prefix="/api/sensors", tags=["Sensores"])
admin_only = require_roles("Administrador")
staff = require_roles(*STAFF)

SensorType = Literal["Multiparámetro", "Temperatura", "Humedad", "Humo", "Viento"]


def hash_key(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def new_ingest_key() -> str:
    return "bra_" + secrets.token_hex(24)


class SensorCreate(CamelModel):
    code: str = Field(min_length=3, max_length=30, pattern=r"^[A-Za-z0-9-]+$")
    name: str = Field(min_length=3, max_length=120)
    sensor_type: SensorType = "Multiparámetro"
    zone_code: str = Field(min_length=2, max_length=40)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    altitude_m: int | None = Field(default=None, ge=0, le=6000)
    report_interval_sec: int = Field(default=60, ge=10, le=3600)


class SensorUpdate(CamelModel):
    name: str | None = Field(default=None, min_length=3, max_length=120)
    sensor_type: SensorType | None = None
    zone_code: str | None = Field(default=None, min_length=2, max_length=40)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    altitude_m: int | None = Field(default=None, ge=0, le=6000)
    report_interval_sec: int | None = Field(default=None, ge=10, le=3600)


class StatusChange(CamelModel):
    reason: str = Field(min_length=5, max_length=500)


def _get(db: Session, sensor_id: int) -> Sensor:
    sensor = db.get(Sensor, sensor_id)
    if not sensor:
        raise ApiError(404, "Sensor no encontrado.")
    return sensor


def _check_zone(db: Session, code: str) -> str:
    code = code.strip().upper()
    if not db.get(Zone, code):
        raise ApiError(400, f"La zona {code} no existe.")
    return code


@router.get("/zones")
def zones(_: User = Depends(staff), db: Session = Depends(get_db)):
    return {"items": [{"code": z.code, "name": z.name} for z in db.scalars(select(Zone).order_by(Zone.name))]}


@router.get("")
def list_sensors(status: str | None = None, _: User = Depends(staff), db: Session = Depends(get_db)):
    stmt = select(Sensor).order_by(Sensor.code)
    if status:
        stmt = stmt.where(Sensor.status == status)
    return {"items": [sensor_out(s) for s in db.scalars(stmt).unique().all()]}


@router.get("/{sensor_id}")
def get_sensor(sensor_id: int, _: User = Depends(staff), db: Session = Depends(get_db)):
    return {"item": sensor_out(_get(db, sensor_id))}


@router.post("", status_code=201)
def create_sensor(body: SensorCreate, request: Request, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    key = new_ingest_key()
    sensor = Sensor(
        code=body.code.upper(), name=body.name.strip(), sensor_type=body.sensor_type,
        zone_code=_check_zone(db, body.zone_code), latitude=body.latitude, longitude=body.longitude,
        altitude_m=body.altitude_m, report_interval_sec=body.report_interval_sec, ingest_key_hash=hash_key(key),
    )
    db.add(sensor)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise ApiError(409, f"Ya existe un sensor con el código {body.code.upper()}.")
    record(db, admin, "SENSOR_CREATED", "sensor", sensor.id, {"code": sensor.code}, request)
    db.commit()
    db.refresh(sensor)
    return {"item": sensor_out(sensor), "ingestKey": key,
            "notice": "Guarde la clave de ingesta: no se volverá a mostrar."}


@router.patch("/{sensor_id}")
def update_sensor(sensor_id: int, body: SensorUpdate, request: Request,
                  admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    sensor = _get(db, sensor_id)
    data = body.model_dump(exclude_unset=True)
    if "zone_code" in data and data["zone_code"]:
        data["zone_code"] = _check_zone(db, data["zone_code"])
    changes = {}
    for name, value in data.items():
        if value is not None and getattr(sensor, name) != value:
            changes[name] = [getattr(sensor, name), value]
            setattr(sensor, name, value)
    if changes:
        record(db, admin, "SENSOR_UPDATED", "sensor", sensor.id, {"code": sensor.code, "changes": changes}, request)
    db.commit()
    db.refresh(sensor)
    return {"item": sensor_out(sensor)}


def _change_status(target: str, action: str):
    def handler(sensor_id: int, body: StatusChange, request: Request,
                admin: User = Depends(admin_only), db: Session = Depends(get_db)):
        sensor = _get(db, sensor_id)
        if sensor.status == target:
            raise ApiError(409, f'El sensor ya está en estado "{target}".')
        previous = sensor.status
        sensor.status = target
        sensor.deactivated_at = utcnow() if target == "Inactivo" else None
        if target == "Activo":
            sensor.needs_review = False
        record(db, admin, action, "sensor", sensor.id,
               {"code": sensor.code, "from": previous, "to": target, "reason": body.reason}, request)
        db.commit()
        db.refresh(sensor)
        return {"item": sensor_out(sensor)}

    return handler


router.post("/{sensor_id}/deactivate")(_change_status("Inactivo", "SENSOR_DEACTIVATED"))
router.post("/{sensor_id}/maintenance")(_change_status("Mantenimiento", "SENSOR_MAINTENANCE"))
router.post("/{sensor_id}/activate")(_change_status("Activo", "SENSOR_ACTIVATED"))


@router.post("/{sensor_id}/ingest-key")
def rotate_key(sensor_id: int, request: Request, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    sensor = _get(db, sensor_id)
    key = new_ingest_key()
    sensor.ingest_key_hash = hash_key(key)
    record(db, admin, "SENSOR_KEY_ROTATED", "sensor", sensor.id, {"code": sensor.code}, request)
    db.commit()
    return {"item": sensor_out(sensor), "ingestKey": key,
            "notice": "La clave anterior dejó de funcionar. Guarde la nueva: no se volverá a mostrar."}


@router.get("/{sensor_id}/readings")
def sensor_readings(
    sensor_id: int,
    quality: Literal["Válida", "Inconsistente", "Descartada"] | None = None,
    limit: int = Query(default=50, ge=1, le=500),
    _: User = Depends(staff),
    db: Session = Depends(get_db),
):
    sensor = _get(db, sensor_id)
    stmt = select(Reading).where(Reading.sensor_id == sensor.id).order_by(Reading.recorded_at.desc()).limit(limit)
    if quality:
        stmt = stmt.where(Reading.quality == quality)
    return {"sensor": sensor_out(sensor), "items": [reading_out(r) for r in db.scalars(stmt)]}
