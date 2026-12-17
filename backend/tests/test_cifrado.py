"""HU-37: cifrado de datos en tránsito (solo HTTPS) y en reposo (AES-256), y contraseñas con hash."""
import base64

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.db import SessionLocal
from app.main import app
from app.models import Alert, User
from tests.conftest import PASSWORD


def test_trafico_sin_cifrar_se_rechaza_y_https_lleva_hsts(client):
    with TestClient(app, base_url="http://testserver") as plain:
        r = plain.get("/api/health")
        assert r.status_code == 403 and r.json()["code"] == "HTTPS_REQUIRED"
        # Detrás de un proxy que termina TLS, el encabezado indica la conexión cifrada original
        assert plain.get("/api/health", headers={"X-Forwarded-Proto": "https"}).status_code == 200
    r = client.get("/api/health")
    assert r.status_code == 200 and "max-age" in r.headers["strict-transport-security"]


def test_contrasenas_guardadas_solo_con_hash_bcrypt():
    with SessionLocal() as db:
        hashes = db.scalars(select(User.password_hash)).all()
    assert hashes and all(h.startswith("$2b$") and PASSWORD not in h for h in hashes)
