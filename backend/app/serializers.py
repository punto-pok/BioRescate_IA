"""Conversión de modelos a JSON (camelCase) para las respuestas de la API."""
from datetime import timedelta

from .crypto import decrypt
from .models import Alert, Incident, IncidentEntry, Reading, Sensor, utcnow
from .schemas import iso


def sensor_out(s: Sensor) -> dict:
    delayed = False
    if s.status == "Activo" and s.last_reading_at is not None:
        delayed = utcnow() - s.last_reading_at > timedelta(seconds=s.report_interval_sec * 2)
    return {
        "id": s.id,
        "code": s.code,
        "name": s.name,
        "sensorType": s.sensor_type,
        "zoneCode": s.zone_code,
        "zoneName": s.zone.name if s.zone else None,
        "latitude": s.latitude,
        "longitude": s.longitude,
        "altitudeM": s.altitude_m,
        "reportIntervalSec": s.report_interval_sec,
        "status": s.status,
        "needsReview": s.needs_review,
        "lastReadingAt": iso(s.last_reading_at),
        "delayed": delayed,
        "createdAt": iso(s.created_at),
        "deactivatedAt": iso(s.deactivated_at),
    }


def reading_out(r: Reading) -> dict:
    return {
        "id": r.id,
        "sensorId": r.sensor_id,
        "temperatureC": r.temperature_c,
        "humidityPct": r.humidity_pct,
        "smokePpm": r.smoke_ppm,
        "windSpeedKmh": r.wind_speed_kmh,
        "windDirectionDeg": r.wind_direction_deg,
        "recordedAt": iso(r.recorded_at),
        "receivedAt": iso(r.received_at),
        "quality": r.quality,
        "issues": r.issues or [],
        "riskScore": r.risk_score,
    }


def alert_out(a: Alert, include_photo: bool = False) -> dict:
    data = {
        "id": a.id,
        "code": a.code,
        "source": a.source,
        "sensorCode": a.sensor.code if a.sensor else None,
        "zoneCode": a.zone_code,
        "zoneName": a.zone.name if a.zone else "Zona sin catalogar",
        "latitude": a.latitude,
        "longitude": a.longitude,
        "severity": a.severity,
        "riskScore": a.risk_score,
        "status": a.status,
        "description": a.description,
        "groupedReadings": a.grouped_readings,
        "hasPhoto": bool(a.photo),
        "reporterName": a.reporter.full_name if a.reporter else None,
        "reviewerName": a.reviewer.full_name if a.reviewer else None,
        "reviewReason": a.review_reason,
        "reviewedAt": iso(a.reviewed_at),
        "incidentId": a.incident_id,
        "incidentCode": a.incident.code if a.incident else None,
        "detectedAt": iso(a.detected_at),
        "updatedAt": iso(a.updated_at),
    }
    if include_photo:
        data["photo"] = decrypt(a.photo)  # HU-37: en la base está cifrada con AES-256-GCM
    return data


def entry_out(e: IncidentEntry) -> dict:
    return {
        "id": e.id,
        "createdAt": iso(e.created_at),
        "authorName": e.author_name,
        "type": e.entry_type,
        "message": e.message,
    }


def incident_out(i: Incident, with_entries: bool = False) -> dict:
    data = {
        "id": i.id,
        "code": i.code,
        "title": i.title,
        "zoneCode": i.zone_code,
        "zoneName": i.zone.name if i.zone else "Zona sin catalogar",
        "latitude": i.latitude,
        "longitude": i.longitude,
        "severity": i.severity,
        "status": i.status,
        "originAlertId": i.origin_alert_id,
        "openedAt": iso(i.opened_at),
        "closedAt": iso(i.closed_at),
        "closingSummary": i.closing_summary,
    }
    if with_entries:
        data["entries"] = [entry_out(e) for e in i.entries]
    return data
