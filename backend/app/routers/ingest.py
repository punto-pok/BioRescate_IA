"""HU-02: recepción de lecturas periódicas por HTTPS (clave por sensor, sin JWT).
HU-05: cada lectura se valida y solo las válidas pasan al motor de detección."""
from datetime import datetime, timezone

from fastapi import APIRouter, Body, Depends, Header
from fastapi.exceptions import RequestValidationError
from pydantic import Field, ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..audit import record
from ..db import get_db
from ..models import Reading, Sensor, utcnow
from ..schemas import CamelModel
from ..security import ApiError
from ..services.alerts import detect_and_alert
from ..services.validation import validate_reading
from .sensors import hash_key

router = APIRouter(prefix="/api/ingest", tags=["Ingesta de sensores"])

MAX_BATCH = 100
ANOMALY_STREAK = 3


class ReadingIn(CamelModel):
    temperature_c: float | None = None
    humidity_pct: float | None = None
    smoke_ppm: float | None = None
    wind_speed_kmh: float | None = None
    wind_direction_deg: float | None = None
    recorded_at: datetime | None = None


class BatchIn(CamelModel):
    readings: list[ReadingIn] = Field(min_length=1, max_length=MAX_BATCH)


FIELDS = ("temperature_c", "humidity_pct", "smoke_ppm", "wind_speed_kmh", "wind_direction_deg")


def _flag_anomaly_streak(db: Session, sensor: Sensor) -> None:
    """HU-05 (criterio 3): tras 3 lecturas anómalas seguidas se avisa al administrador."""
    last = db.scalars(
        select(Reading.quality).where(Reading.sensor_id == sensor.id)
        .order_by(Reading.recorded_at.desc()).limit(ANOMALY_STREAK)
    ).all()
    if len(last) == ANOMALY_STREAK and all(q != "Válida" for q in last) and not sensor.needs_review:
        sensor.needs_review = True
        record(db, None, "SENSOR_ANOMALY_STREAK", "sensor", sensor.id,
               {"code": sensor.code, "consecutive": ANOMALY_STREAK})


def _ingest_one(db: Session, sensor: Sensor, item: ReadingIn) -> dict:
    values = {f: getattr(item, f) for f in FIELDS}
    if all(v is None for v in values.values()):
        raise ApiError(400, "La lectura no contiene mediciones.")
    now = utcnow()
    recorded_at = item.recorded_at or now
    if recorded_at.tzinfo is None:
        recorded_at = recorded_at.replace(tzinfo=timezone.utc)

    previous = db.scalar(
        select(Reading).where(Reading.sensor_id == sensor.id, Reading.quality == "Válida",
                              Reading.recorded_at < recorded_at)
        .order_by(Reading.recorded_at.desc()).limit(1)
    )
    result = validate_reading(values, recorded_at, now, previous)
    reading = Reading(sensor_id=sensor.id, recorded_at=recorded_at, quality=result.quality,
                      issues=result.issues, **values)
    db.add(reading)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise ApiError(409, "Ya existe una lectura de este sensor con la misma marca de tiempo.")

    alert, action = None, "none"
    if result.quality == "Válida":
        if sensor.last_reading_at is None or recorded_at > sensor.last_reading_at:
            sensor.last_reading_at = recorded_at
        alert, action = detect_and_alert(db, sensor, reading)
    else:
        _flag_anomaly_streak(db, sensor)
    db.commit()
    return {
        "readingId": reading.id,
        "quality": result.quality,
        "issues": result.issues,
        "riskScore": reading.risk_score,
        "alert": None if alert is None else {
            "code": alert.code, "severity": alert.severity, "action": action,
        },
    }


@router.post("/readings", status_code=201)
def ingest(payload: dict = Body(...), x_sensor_key: str | None = Header(default=None),
           db: Session = Depends(get_db)):
    """Acepta una lectura `{temperatureC, ...}` o un lote `{readings: [...]}` (máx. 100)."""
    if not x_sensor_key:
        raise ApiError(401, "Falta la clave del sensor (cabecera X-Sensor-Key).")
    sensor = db.scalar(select(Sensor).where(Sensor.ingest_key_hash == hash_key(x_sensor_key)))
    if not sensor:
        raise ApiError(401, "Clave de sensor inválida.")
    if sensor.status != "Activo":
        raise ApiError(409, f'El sensor {sensor.code} está en estado "{sensor.status}" y no puede enviar lecturas.')

    try:
        body = BatchIn.model_validate(payload) if "readings" in payload else ReadingIn.model_validate(payload)
    except ValidationError as exc:
        raise RequestValidationError(exc.errors())

    if isinstance(body, BatchIn):
        results = []
        for item in body.readings:
            try:
                results.append(_ingest_one(db, sensor, item))
            except ApiError as err:
                results.append({"error": err.detail["error"], "status": err.status_code})
        return {"sensor": sensor.code, "results": results}
    return {"sensor": sensor.code, **_ingest_one(db, sensor, body)}
