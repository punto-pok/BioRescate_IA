"""HU-12 (clasificar zonas por riesgo), HU-13 (mapa dinámico con perímetro y zonas)
y HU-14 (capas activables). Todo en GeoJSON (RFC 7946)."""
from datetime import timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Alert, Incident, Reading, Sensor, User, Zone, utcnow
from ..schemas import iso
from ..security import ALL_ROLES, STAFF, ApiError, require_roles
from ..serializers import reading_out, sensor_out
from ..services.geo import circle, point
from ..services.risk import risk_level

router = APIRouter(prefix="/api", tags=["Mapa y riesgo"])
everyone = require_roles(*ALL_ROLES)
staff = require_roles(*STAFF)

LAYERS = ("sensors", "zones", "alerts", "incidents", "perimeters")
CITIZEN_LAYERS = ("zones", "alerts", "perimeters")
ZONE_RADIUS_KM = 3.0
PERIMETER_KM = {"Baja": 0.3, "Media": 0.6, "Alta": 1.2, "Crítica": 2.0}
RECENT_READING = timedelta(hours=6)


def latest_valid_readings(db: Session) -> dict[int, Reading]:
    since = utcnow() - RECENT_READING
    rows = db.scalars(
        select(Reading).where(Reading.quality == "Válida", Reading.recorded_at >= since)
        .order_by(Reading.recorded_at.desc())
    ).all()
    latest: dict[int, Reading] = {}
    for r in rows:
        latest.setdefault(r.sensor_id, r)
    return latest


def zone_risks(db: Session) -> list[dict]:
    """HU-12: nivel de riesgo de cada zona = el mayor índice reciente de sus sensores activos."""
    latest = latest_valid_readings(db)
    sensors = db.scalars(select(Sensor).where(Sensor.status == "Activo")).unique().all()
    out = []
    for zone in db.scalars(select(Zone).order_by(Zone.name)):
        mine = [s for s in sensors if s.zone_code == zone.code]
        scores = [latest[s.id].risk_score for s in mine if s.id in latest and latest[s.id].risk_score is not None]
        score = max(scores) if scores else None
        out.append({
            "zoneCode": zone.code, "zoneName": zone.name, "latitude": zone.latitude, "longitude": zone.longitude,
            "activeSensors": len(mine), "reportingSensors": len(scores),
            "riskScore": score, "riskLevel": risk_level(score),
        })
    return out


@router.get("/zones/risk")
def zones_risk(_: User = Depends(everyone), db: Session = Depends(get_db)):
    return {"items": zone_risks(db)}


@router.get("/map/overview")
def map_overview(
    layers: str = Query(default=",".join(LAYERS), description="Capas separadas por coma"),
    alert_hours: int = Query(default=48, ge=1, le=720, alias="alertHours"),
    user: User = Depends(everyone),
    db: Session = Depends(get_db),
):
    wanted = [l.strip() for l in layers.split(",") if l.strip()]
    invalid = [l for l in wanted if l not in LAYERS]
    if invalid or not wanted:
        raise ApiError(400, f"Capas inválidas: {', '.join(invalid) or 'ninguna'}. Permitidas: {', '.join(LAYERS)}.")
    if user.role == "Ciudadano":
        wanted = [l for l in wanted if l in CITIZEN_LAYERS]

    features = []
    if "zones" in wanted:
        for z in zone_risks(db):
            features.append({
                "type": "Feature", "id": f"zone-{z['zoneCode']}",
                "geometry": circle(z["latitude"], z["longitude"], ZONE_RADIUS_KM),
                "properties": {"layer": "zones", **z},
            })
    if "sensors" in wanted:
        latest = latest_valid_readings(db)
        for s in db.scalars(select(Sensor).where(Sensor.status != "Inactivo")).unique():
            reading = latest.get(s.id)
            features.append({
                "type": "Feature", "id": f"sensor-{s.id}", "geometry": point(s.latitude, s.longitude),
                "properties": {"layer": "sensors", **sensor_out(s),
                               "lastReading": reading_out(reading) if reading else None,
                               "riskLevel": risk_level(reading.risk_score if reading else None)},
            })
    if "alerts" in wanted:
        since = utcnow() - timedelta(hours=alert_hours)
        alerts = db.scalars(select(Alert).where(
            (Alert.status == "Pendiente") | ((Alert.status == "Confirmada") & (Alert.detected_at >= since))
        )).unique()
        for a in alerts:
            features.append({
                "type": "Feature", "id": f"alert-{a.id}", "geometry": point(a.latitude, a.longitude),
                "properties": {"layer": "alerts", "id": a.id, "code": a.code, "source": a.source,
                               "severity": a.severity, "status": a.status, "riskScore": a.risk_score,
                               "zoneName": a.zone.name if a.zone else "Zona sin catalogar",
                               "detectedAt": iso(a.detected_at)},
            })
    if "incidents" in wanted or "perimeters" in wanted:
        for i in db.scalars(select(Incident).where(Incident.status != "Cerrado")).unique():
            props = {"id": i.id, "code": i.code, "title": i.title, "severity": i.severity, "status": i.status,
                     "zoneName": i.zone.name if i.zone else "Zona sin catalogar", "openedAt": iso(i.opened_at)}
            if "incidents" in wanted:
                features.append({"type": "Feature", "id": f"incident-{i.id}",
                                 "geometry": point(i.latitude, i.longitude),
                                 "properties": {"layer": "incidents", **props}})
            if "perimeters" in wanted:
                radius = PERIMETER_KM[i.severity]
                features.append({"type": "Feature", "id": f"perimeter-{i.id}",
                                 "geometry": circle(i.latitude, i.longitude, radius),
                                 "properties": {"layer": "perimeters", "radiusKm": radius,
                                                "estimated": True, **props}})
    return {"type": "FeatureCollection", "generatedAt": iso(utcnow()), "layers": wanted, "features": features}
