"""HU-30: configurar umbrales de detección, intervalos de reporte y alertas por zona."""
from fastapi import APIRouter, Depends, Request
from pydantic import Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import audit
from ..db import get_db
from ..models import Sensor, User, Zone
from ..schemas import CamelModel
from ..security import STAFF, ApiError, require_roles

router = APIRouter(prefix="/api/zones", tags=["Zonas y umbrales"])
staff = require_roles(*STAFF)
# HU-30: el administrador y el analista ambiental calibran los umbrales
calibrators = require_roles("Administrador", "Analista")


class ZoneConfigIn(CamelModel):
    temp_warn: float = Field(ge=-30, le=60)
    temp_crit: float = Field(ge=-30, le=60)
    humidity_warn: float = Field(ge=0, le=100)
    humidity_crit: float = Field(ge=0, le=100)
    smoke_warn: float = Field(ge=0, le=1000)
    smoke_crit: float = Field(ge=0, le=1000)
    cooldown_minutes: int = Field(ge=5, le=240)
    auto_alerts: bool
    report_interval_sec: int | None = Field(default=None, ge=10, le=3600)

    @model_validator(mode="after")
    def coherent(self):
        if self.temp_warn >= self.temp_crit:
            raise ValueError("La temperatura de advertencia debe ser menor que la crítica")
        if self.smoke_warn >= self.smoke_crit:
            raise ValueError("El humo de advertencia debe ser menor que el crítico")
        if self.humidity_warn <= self.humidity_crit:
            raise ValueError("La humedad de advertencia debe ser mayor que la crítica (la humedad baja es la peligrosa)")
        return self


FIELDS = ("temp_warn", "temp_crit", "humidity_warn", "humidity_crit", "smoke_warn", "smoke_crit",
          "cooldown_minutes", "auto_alerts")


def zone_out(zone: Zone, sensors: list[Sensor]) -> dict:
    return {
        "code": zone.code,
        "name": zone.name,
        "thresholds": {
            "tempWarn": zone.temp_warn, "tempCrit": zone.temp_crit,
            "humidityWarn": zone.humidity_warn, "humidityCrit": zone.humidity_crit,
            "smokeWarn": zone.smoke_warn, "smokeCrit": zone.smoke_crit,
        },
        "cooldownMinutes": zone.cooldown_minutes,
        "autoAlerts": zone.auto_alerts,
        "sensors": [{"id": s.id, "code": s.code, "reportIntervalSec": s.report_interval_sec, "status": s.status}
                    for s in sensors],
    }


def _sensors_of(db: Session, code: str) -> list[Sensor]:
    return list(db.scalars(select(Sensor).where(Sensor.zone_code == code).order_by(Sensor.code)).unique())


@router.get("")
def list_zones(_: User = Depends(staff), db: Session = Depends(get_db)):
    return {"items": [zone_out(z, _sensors_of(db, z.code)) for z in db.scalars(select(Zone).order_by(Zone.name))]}


@router.put("/{code}/config")
def update_zone_config(code: str, body: ZoneConfigIn, request: Request,
                       user: User = Depends(calibrators), db: Session = Depends(get_db)):
    zone = db.get(Zone, code)
    if not zone:
        raise ApiError(404, "Zona no encontrada.")
    sensors = _sensors_of(db, code)
    before = {f: getattr(zone, f) for f in FIELDS}
    for f in FIELDS:
        setattr(zone, f, getattr(body, f))
    after = {f: getattr(zone, f) for f in FIELDS}
    if body.report_interval_sec is not None:
        before["report_interval_sec"] = sorted({s.report_interval_sec for s in sensors})
        for s in sensors:
            s.report_interval_sec = body.report_interval_sec
        after["report_interval_sec"] = body.report_interval_sec
    changed = {f: {"antes": before[f], "despues": after[f]} for f in after if before.get(f) != after[f]}
    audit.record(db, user, "ZONE_CONFIG_UPDATED", "zone", code, {"cambios": changed}, request)
    db.commit()
    return {"item": zone_out(zone, sensors)}
