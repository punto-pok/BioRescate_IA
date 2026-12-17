"""HU-28 (login, roles y cierre por inactividad) y HU-29 (auditoría inmutable)."""
from datetime import timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.db import SessionLocal, engine
from app.models import User, UserSession, utcnow
from tests.conftest import EMAILS, PASSWORD


def test_login_ok_devuelve_token_rol_y_minutos_de_inactividad(client):
    r = client.post("/api/auth/login", json={"email": EMAILS["coord"], "password": PASSWORD})
    assert r.status_code == 200
    body = r.json()
    assert body["user"]["role"] == "Coordinador"
    assert body["token"] and body["sessionIdleMinutes"] == 30


def test_login_incorrecto_401_y_queda_auditado(client, auth):
    r = client.post("/api/auth/login", json={"email": EMAILS["admin"], "password": "mala-clave"})
    assert r.status_code == 401
    assert r.json()["code"] == "INVALID_CREDENTIALS"
    logs = client.get("/api/audit?action=AUTH_LOGIN_FAILED", headers=auth("admin")).json()["items"]
    assert any(l["details"]["email"] == EMAILS["admin"] for l in logs)


def test_contrasenas_guardadas_con_bcrypt(client):
    with SessionLocal() as db:
        hashes = [u.password_hash for u in db.query(User).all()]
    assert hashes and all(h.startswith("$2b$") and PASSWORD not in h for h in hashes)


def test_sin_token_401_y_rol_no_autorizado_403(client, auth):
    assert client.get("/api/sensors").status_code == 401
    assert client.get("/api/users", headers=auth("coord")).status_code == 403
    assert client.get("/api/audit", headers=auth("analyst")).status_code == 403
    assert client.get("/api/dashboard", headers=auth("citizen")).status_code == 403


def test_admin_crea_usuario_cambia_rol_y_desactiva(client, auth):
    r = client.post("/api/users", headers=auth("admin"), json={
        "fullName": "Nueva Brigadista", "email": "nueva.brig@biorescate.co", "role": "Brigadista",
        "password": "ClaveSegura123"})
    assert r.status_code == 201, r.text
    uid = r.json()["item"]["id"]
    assert client.post("/api/users", headers=auth("admin"), json={
        "fullName": "Duplicado", "email": "nueva.brig@biorescate.co", "role": "Analista",
        "password": "ClaveSegura123"}).status_code == 409

    r = client.patch(f"/api/users/{uid}", headers=auth("admin"), json={"role": "Analista"})
    assert r.json()["item"]["role"] == "Analista"
    client.patch(f"/api/users/{uid}", headers=auth("admin"), json={"isActive": False})
    r = client.post("/api/auth/login", json={"email": "nueva.brig@biorescate.co", "password": "ClaveSegura123"})
    assert r.status_code == 403


def test_rol_invalido_400_con_mensaje(client, auth):
    r = client.post("/api/users", headers=auth("admin"), json={
        "fullName": "X Y Z", "email": "xyz@biorescate.co", "role": "Jefe", "password": "ClaveSegura123"})
    assert r.status_code == 400
    assert "role" in r.json()["error"]


def test_auditoria_es_inmutable_en_la_base_de_datos(client, auth):
    client.get("/api/users", headers=auth("admin"))
    with pytest.raises(DBAPIError, match="inmutable"):
        with engine.begin() as conn:
            conn.execute(text("UPDATE audit_logs SET action = 'HACK'"))
    with pytest.raises(DBAPIError, match="inmutable"):
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM audit_logs"))


def test_logout_invalida_el_token(client):
    token = client.post("/api/auth/login", json={"email": EMAILS["brig"], "password": PASSWORD}).json()["token"]
    h = {"Authorization": f"Bearer {token}"}
    assert client.get("/api/auth/me", headers=h).status_code == 200
    assert client.post("/api/auth/logout", headers=h).status_code == 200
    r = client.get("/api/auth/me", headers=h)
    assert r.status_code == 401 and r.json()["code"] == "SESSION_ENDED"


def test_sesion_se_cierra_por_inactividad(client, auth):
    token = client.post("/api/auth/login", json={"email": EMAILS["rescue"], "password": PASSWORD}).json()["token"]
    with SessionLocal() as db:
        session = db.query(UserSession).order_by(UserSession.created_at.desc()).first()
        session.last_activity_at = utcnow() - timedelta(minutes=31)
        db.commit()
    r = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401 and r.json()["code"] == "SESSION_IDLE_TIMEOUT"
    logs = client.get("/api/audit?action=AUTH_SESSION_TIMEOUT", headers=auth("admin")).json()["items"]
    assert logs


def test_consultas_automaticas_no_mantienen_viva_la_sesion(client):
    token = client.post("/api/auth/login", json={"email": EMAILS["rescue"], "password": PASSWORD}).json()["token"]
    h = {"Authorization": f"Bearer {token}"}
    with SessionLocal() as db:
        session = db.query(UserSession).order_by(UserSession.created_at.desc()).first()
        session.last_activity_at = utcnow() - timedelta(minutes=29)
        db.commit()
        sid = session.id
    # El panel consulta la API sola cada pocos segundos: eso no cuenta como actividad del usuario
    assert client.get("/api/auth/me", headers={**h, "X-Background": "1"}).status_code == 200
    with SessionLocal() as db:
        session = db.get(UserSession, sid)
        session.last_activity_at = session.last_activity_at - timedelta(minutes=2)
        db.commit()
    r = client.get("/api/auth/me", headers=h)
    assert r.status_code == 401 and r.json()["code"] == "SESSION_IDLE_TIMEOUT"
