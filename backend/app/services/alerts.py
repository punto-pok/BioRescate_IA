"""HU-06/HU-07: detección sobre lecturas válidas y alertas automáticas agrupadas.
HU-26: apertura de incidentes (usada también al confirmar una alerta en HU-09)."""
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import record
from ..models import Alert, Incident, IncidentEntry, Reading, Sensor, User, utcnow
from .risk import SEVERITY_ORDER, evaluate


def assign_code(obj, prefix: str) -> None:
    """Código legible y único a partir del id: ALT-2026-0007, INC-2026-0003."""
    obj.code = f"{prefix}-{utcnow().year}-{obj.id:04d}"


def detect_and_alert(db: Session, sensor: Sensor, reading: Reading) -> tuple[Alert | None, str]:
    """Evalúa una lectura VÁLIDA. Devuelve (alerta, acción) con acción en
    'none' | 'created' | 'grouped' | 'escalated'."""
    result = evaluate(reading, sensor.zone)
    reading.risk_score = result.score
    if result.severity is None or not sensor.zone.auto_alerts:
        return None, "none"

    since = utcnow() - timedelta(minutes=sensor.zone.cooldown_minutes)
    open_alert = db.scalar(
        select(Alert)
        .where(Alert.sensor_id == sensor.id, Alert.source == "Automática",
               Alert.status == "Pendiente", Alert.detected_at >= since)
        .order_by(Alert.detected_at.desc())
        .limit(1)
    )
    detail = " ".join(result.reasons)

    if open_alert:
        open_alert.grouped_readings += 1
        if SEVERITY_ORDER[result.severity] > SEVERITY_ORDER[open_alert.severity]:
            previous = open_alert.severity
            open_alert.severity = result.severity
            open_alert.risk_score = result.score
            open_alert.reading_id = reading.id
            open_alert.description = f"Posible foco detectado por {sensor.code}. {detail}"
            record(db, None, "ALERT_ESCALATED", "alert", open_alert.id,
                   {"code": open_alert.code, "from": previous, "to": result.severity})
            return open_alert, "escalated"
        open_alert.risk_score = max(open_alert.risk_score or 0, result.score)
        return open_alert, "grouped"

    alert = Alert(
        source="Automática",
        sensor_id=sensor.id,
        reading_id=reading.id,
        zone_code=sensor.zone_code,
        latitude=sensor.latitude,
        longitude=sensor.longitude,
        severity=result.severity,
        risk_score=result.score,
        description=f"Posible foco detectado por {sensor.code}. {detail}",
        detected_at=reading.recorded_at,
    )
    db.add(alert)
    db.flush()
    assign_code(alert, "ALT")
    record(db, None, "ALERT_GENERATED", "alert", alert.id,
           {"code": alert.code, "severity": alert.severity, "riskScore": result.score, "sensor": sensor.code})
    return alert, "created"


def open_incident(db: Session, user: User, *, title: str, zone_code: str | None, latitude: float,
                  longitude: float, severity: str, origin: Alert | None = None, request=None) -> Incident:
    incident = Incident(title=title, zone_code=zone_code, latitude=latitude, longitude=longitude,
                        severity=severity, opened_by=user.id, origin_alert_id=origin.id if origin else None)
    db.add(incident)
    db.flush()
    assign_code(incident, "INC")
    db.add(IncidentEntry(incident_id=incident.id, author_id=user.id, author_name=user.full_name,
                         entry_type="APERTURA", message=f"Incidente abierto: {title}."))
    if origin:
        db.add(IncidentEntry(incident_id=incident.id, author_id=user.id, author_name=user.full_name,
                             entry_type="ALERTA",
                             message=f"Originado por la alerta {origin.code} ({origin.source}, severidad "
                                     f"{origin.severity}). Motivo de confirmación: {origin.review_reason}"))
    record(db, user, "INCIDENT_OPENED", "incident", incident.id,
           {"code": incident.code, "originAlert": origin.code if origin else None}, request)
    return incident
