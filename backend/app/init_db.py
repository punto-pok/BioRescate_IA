"""Crea el esquema, el trigger de inmutabilidad de auditoría (HU-29) y los datos semilla.

Uso:  python -m app.init_db          (crea lo que falte y siembra datos)
      python -m app.init_db --reset  (borra todo y vuelve a crear)
"""
import hashlib
import sys

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from .config import get_settings
from .db import Base, engine
from .models import Sensor, User, Zone
from .security import hash_password

IMMUTABLE_AUDIT_SQL = """
CREATE OR REPLACE FUNCTION audit_logs_inmutable() RETURNS trigger AS $$
BEGIN
  RAISE EXCEPTION 'La bitácora de auditoría es inmutable: no se permite %', TG_OP;
END;
$$ LANGUAGE plpgsql;
DROP TRIGGER IF EXISTS trg_audit_logs_inmutable ON audit_logs;
CREATE TRIGGER trg_audit_logs_inmutable BEFORE UPDATE OR DELETE ON audit_logs
  FOR EACH ROW EXECUTE FUNCTION audit_logs_inmutable();
"""

SEED_USERS = [
    ("Laura Administradora", "admin@biorescate.co", "Administrador"),
    ("Carlos Coordinador", "coordinador@biorescate.co", "Coordinador"),
    ("Ana Analista", "analista@biorescate.co", "Analista"),
    ("Brayan Brigadista", "brigadista@biorescate.co", "Brigadista"),
    ("Diana Operadora de Dron", "dron@biorescate.co", "Operador de dron"),
    ("Camilo Ciudadano", "ciudadano@biorescate.co", "Ciudadano"),
]

SEED_ZONES = [
    # código, nombre, lat, lng
    ("PNN-NEVADOS-BRISAS", "PNN Los Nevados · Sector Brisas", 4.9078, -75.3555),
    ("PARAMO-LETRAS", "Páramo de Letras", 5.0450, -75.3330),
    ("LAGUNA-OTUN", "Laguna del Otún", 4.7810, -75.4150),
]

SEED_SENSORS = [
    # código, nombre, zona, lat, lng, altitud
    ("BIO-BRI-01", "Estación Brisas Norte", "PNN-NEVADOS-BRISAS", 4.9121, -75.3512, 4150),
    ("BIO-LET-01", "Estación Alto de Letras", "PARAMO-LETRAS", 5.0423, -75.3358, 3680),
    ("BIO-OTU-01", "Estación Laguna del Otún", "LAGUNA-OTUN", 4.7836, -75.4122, 3950),
]


def dev_key(code: str) -> str:
    """Clave de ingesta de DESARROLLO para el simulador (en producción se generan al registrar)."""
    return f"dev-{code.lower()}"


def seed(db: Session) -> None:
    password = hash_password(get_settings().seed_password)
    for name, email, role in SEED_USERS:
        if not db.scalar(select(User).where(User.email == email)):
            db.add(User(full_name=name, email=email, role=role, password_hash=password))
    for code, name, lat, lng in SEED_ZONES:
        if not db.get(Zone, code):
            db.add(Zone(code=code, name=name, latitude=lat, longitude=lng))
    db.flush()
    for code, name, zone, lat, lng, alt in SEED_SENSORS:
        if not db.scalar(select(Sensor).where(Sensor.code == code)):
            db.add(Sensor(code=code, name=name, sensor_type="Multiparámetro", zone_code=zone, latitude=lat,
                          longitude=lng, altitude_m=alt, report_interval_sec=60,
                          ingest_key_hash=hashlib.sha256(dev_key(code).encode()).hexdigest()))
    db.commit()


def init(reset: bool = False, bind=engine) -> None:
    if reset:
        Base.metadata.drop_all(bind)
    Base.metadata.create_all(bind)
    with bind.begin() as conn:
        conn.execute(text(IMMUTABLE_AUDIT_SQL))
    with Session(bind) as db:
        seed(db)


if __name__ == "__main__":
    init(reset="--reset" in sys.argv)
    print("Base de datos lista (esquema, trigger de auditoría y datos semilla).")
