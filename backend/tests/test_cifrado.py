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


def test_fotos_de_reportes_guardadas_cifradas_con_aes256(client, auth):
    photo = "data:image/png;base64," + base64.b64encode(b"\x89PNG foto del incendio").decode()
    r = client.post("/api/alerts/manual", headers=auth("brig"), json={
        "latitude": 4.785, "longitude": -75.41, "description": "Llamas visibles junto al sendero", "photo": photo})
    assert r.status_code == 201, r.text
    alert_id = r.json()["item"]["id"]
    with SessionLocal() as db:
        stored = db.get(Alert, alert_id).photo
    assert stored.startswith("aes256gcm:") and "PNG" not in stored and photo not in stored
    full = client.get(f"/api/alerts/{alert_id}", headers=auth("coord")).json()["item"]
    assert full["photo"] == photo
