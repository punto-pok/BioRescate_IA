"""Modelo de datos de BioRescate AI."""
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base

ROLES = (
    "Administrador",
    "Coordinador",
    "Analista",
    "Brigadista",
    "Rescatista",
    "Ciudadano",
)
SENSOR_TYPES = ("Multiparámetro", "Temperatura", "Humedad", "Humo", "Viento")
SENSOR_STATUSES = ("Activo", "Mantenimiento", "Inactivo")
QUALITY = ("Válida", "Inconsistente", "Descartada")
SEVERITIES = ("Baja", "Media", "Alta", "Crítica")
ALERT_STATUSES = ("Pendiente", "Confirmada", "Descartada")
# HU-26: la alerta es el estado "detectado"; al confirmarla nace el incidente.
INCIDENT_STATUSES = ("Confirmado", "En atención", "Controlado", "Liquidado", "Cerrado")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    """HU-28: usuarios del sistema con un rol."""

    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    full_name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(160), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(100))
    role: Mapped[str] = mapped_column(String(30))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class UserSession(Base):
    """HU-28: sesión de servidor ligada al token, para cerrarla al salir o por inactividad."""

    __tablename__ = "user_sessions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_activity_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    end_reason: Mapped[str | None] = mapped_column(String(20))


class AuditLog(Base):
    """HU-29: bitácora inmutable (un trigger de PostgreSQL bloquea UPDATE y DELETE)."""

    __tablename__ = "audit_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    user_id: Mapped[int | None] = mapped_column(Integer)
    user_email: Mapped[str | None] = mapped_column(String(160))
    user_role: Mapped[str] = mapped_column(String(30))
    action: Mapped[str] = mapped_column(String(60), index=True)
    entity_type: Mapped[str | None] = mapped_column(String(40))
    entity_id: Mapped[str | None] = mapped_column(String(40))
    ip_address: Mapped[str | None] = mapped_column(String(64))
    details: Mapped[dict] = mapped_column(JSONB, default=dict)


class Zone(Base):
    """Zona de monitoreo con sus umbrales de detección."""

    __tablename__ = "zones"
    code: Mapped[str] = mapped_column(String(40), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    temp_warn: Mapped[float] = mapped_column(Float, default=25)
    temp_crit: Mapped[float] = mapped_column(Float, default=32)
    humidity_warn: Mapped[float] = mapped_column(Float, default=35)
    humidity_crit: Mapped[float] = mapped_column(Float, default=20)
    smoke_warn: Mapped[float] = mapped_column(Float, default=80)
    smoke_crit: Mapped[float] = mapped_column(Float, default=150)
    cooldown_minutes: Mapped[int] = mapped_column(Integer, default=30)
    # HU-30: si está apagado, la zona calcula su riesgo pero no genera alertas automáticas
    auto_alerts: Mapped[bool] = mapped_column(Boolean, default=True)


class Sensor(Base):
    """HU-01: inventario georreferenciado de sensores."""

    __tablename__ = "sensors"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(30), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    sensor_type: Mapped[str] = mapped_column(String(30))
    zone_code: Mapped[str] = mapped_column(ForeignKey("zones.code"))
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    altitude_m: Mapped[int | None] = mapped_column(Integer)
    report_interval_sec: Mapped[int] = mapped_column(Integer, default=60)
    status: Mapped[str] = mapped_column(String(20), default="Activo")
    ingest_key_hash: Mapped[str] = mapped_column(String(64), unique=True)
    needs_review: Mapped[bool] = mapped_column(Boolean, default=False)
    last_reading_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    deactivated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    zone: Mapped[Zone] = relationship(lazy="joined")


class Reading(Base):
    """HU-02/HU-05: lectura recibida y su estado de calidad."""

    __tablename__ = "readings"
    __table_args__ = (UniqueConstraint("sensor_id", "recorded_at", name="uq_reading_sensor_time"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    sensor_id: Mapped[int] = mapped_column(ForeignKey("sensors.id"), index=True)
    temperature_c: Mapped[float | None] = mapped_column(Float)
    humidity_pct: Mapped[float | None] = mapped_column(Float)
    smoke_ppm: Mapped[float | None] = mapped_column(Float)
    wind_speed_kmh: Mapped[float | None] = mapped_column(Float)
    wind_direction_deg: Mapped[float | None] = mapped_column(Float)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    quality: Mapped[str] = mapped_column(String(20))
    issues: Mapped[list] = mapped_column(JSONB, default=list)
    risk_score: Mapped[float | None] = mapped_column(Float)


class Incident(Base):
    """HU-26: expediente de incidente."""

    __tablename__ = "incidents"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str | None] = mapped_column(String(20), unique=True)
    title: Mapped[str] = mapped_column(String(160))
    zone_code: Mapped[str | None] = mapped_column(ForeignKey("zones.code"))
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    severity: Mapped[str] = mapped_column(String(10))
    status: Mapped[str] = mapped_column(String(20), default="Confirmado")
    origin_alert_id: Mapped[int | None] = mapped_column(Integer)
    opened_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    opened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    closing_summary: Mapped[str | None] = mapped_column(Text)

    zone: Mapped[Zone | None] = relationship(lazy="joined")
    entries: Mapped[list["IncidentEntry"]] = relationship(
        order_by="IncidentEntry.created_at", lazy="selectin"
    )


class IncidentEntry(Base):
    """HU-26: entrada cronológica de la bitácora del incidente."""

    __tablename__ = "incident_entries"
    id: Mapped[int] = mapped_column(primary_key=True)
    incident_id: Mapped[int] = mapped_column(ForeignKey("incidents.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    author_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    author_name: Mapped[str] = mapped_column(String(120))
    entry_type: Mapped[str] = mapped_column(String(20))
    message: Mapped[str] = mapped_column(Text)


class Alert(Base):
    """HU-07/HU-08/HU-09: alerta automática o reporte manual."""

    __tablename__ = "alerts"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str | None] = mapped_column(String(20), unique=True)
    source: Mapped[str] = mapped_column(String(15))
    sensor_id: Mapped[int | None] = mapped_column(ForeignKey("sensors.id"))
    reading_id: Mapped[int | None] = mapped_column(ForeignKey("readings.id"))
    zone_code: Mapped[str | None] = mapped_column(ForeignKey("zones.code"))
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    severity: Mapped[str] = mapped_column(String(10))
    risk_score: Mapped[float | None] = mapped_column(Float)
    status: Mapped[str] = mapped_column(String(15), default="Pendiente")
    description: Mapped[str] = mapped_column(Text)
    grouped_readings: Mapped[int] = mapped_column(Integer, default=1)
    photo: Mapped[str | None] = mapped_column(Text)
    reporter_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    reviewer_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    review_reason: Mapped[str | None] = mapped_column(Text)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    incident_id: Mapped[int | None] = mapped_column(ForeignKey("incidents.id"))
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    sensor: Mapped[Sensor | None] = relationship(lazy="joined")
    zone: Mapped[Zone | None] = relationship(lazy="joined")
    reporter: Mapped[User | None] = relationship(foreign_keys=[reporter_id], lazy="joined")
    reviewer: Mapped[User | None] = relationship(foreign_keys=[reviewer_id], lazy="joined")
    incident: Mapped[Incident | None] = relationship(lazy="joined")
