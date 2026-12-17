"""HU-01 (sensores), HU-02 (ingesta) y HU-05 (validación de lecturas)."""
from datetime import datetime, timedelta, timezone

from app.services.validation import validate_reading
from tests.conftest import ago, sensor_key, unique

NEW_SENSOR = {"name": "Sensor de prueba", "sensorType": "Humo", "zoneCode": "PARAMO-LETRAS",
              "latitude": 5.04, "longitude": -75.33, "altitudeM": 3600, "reportIntervalSec": 30}


def create_sensor(client, auth):
    r = client.post("/api/sensors", headers=auth("admin"), json={**NEW_SENSOR, "code": unique("TST")})
    assert r.status_code == 201, r.text
    return r.json()


def test_admin_registra_sensor_y_recibe_clave_una_sola_vez(client, auth):
    body = create_sensor(client, auth)
    assert body["ingestKey"].startswith("bra_")
    sid = body["item"]["id"]
    assert "ingestKey" not in client.get(f"/api/sensors/{sid}", headers=auth("admin")).json()
    codes = [s["code"] for s in client.get("/api/sensors", headers=auth("analyst")).json()["items"]]
    assert body["item"]["code"] in codes


def test_coordenadas_fuera_de_rango_se_rechazan_con_mensaje(client, auth):
    r = client.post("/api/sensors", headers=auth("admin"), json={**NEW_SENSOR, "code": "BAD-1", "latitude": 123})
    assert r.status_code == 400
    assert "latitude" in r.json()["error"] and "90" in r.json()["error"]


def test_solo_admin_puede_registrar_y_zona_debe_existir(client, auth):
    assert client.post("/api/sensors", headers=auth("coord"), json={**NEW_SENSOR, "code": "NOPE-1"}).status_code == 403
    r = client.post("/api/sensors", headers=auth("admin"), json={**NEW_SENSOR, "code": "NOPE-2", "zoneCode": "MARTE"})
    assert r.status_code == 400


def test_editar_y_desactivar_sin_borrar_historial(client, auth):
    body = create_sensor(client, auth)
    sid, key = body["item"]["id"], body["ingestKey"]
    assert client.post("/api/ingest/readings", headers={"X-Sensor-Key": key},
                       json={"temperatureC": 12, "humidityPct": 70, "smokePpm": 5}).status_code == 201
    r = client.patch(f"/api/sensors/{sid}", headers=auth("admin"), json={"name": "Sensor renombrado"})
    assert r.json()["item"]["name"] == "Sensor renombrado"

    assert client.post(f"/api/sensors/{sid}/deactivate", headers=auth("admin"), json={"reason": "x"}).status_code == 400
    r = client.post(f"/api/sensors/{sid}/deactivate", headers=auth("admin"), json={"reason": "Equipo dañado por tormenta"})
    assert r.json()["item"]["status"] == "Inactivo"
    r = client.post("/api/ingest/readings", headers={"X-Sensor-Key": key}, json={"temperatureC": 12})
    assert r.status_code == 409
    readings = client.get(f"/api/sensors/{sid}/readings", headers=auth("admin")).json()["items"]
    assert len(readings) == 1


def test_ingesta_requiere_clave_valida(client):
    assert client.post("/api/ingest/readings", json={"temperatureC": 10}).status_code == 401
    assert client.post("/api/ingest/readings", headers={"X-Sensor-Key": "falsa"},
                       json={"temperatureC": 10}).status_code == 401


def test_ingesta_guarda_todos_los_campos_y_actualiza_ultima_lectura(client, auth):
    body = create_sensor(client, auth)
    sid, key = body["item"]["id"], body["ingestKey"]
    reading = {"temperatureC": 11.5, "humidityPct": 72.3, "smokePpm": 6.1, "windSpeedKmh": 14,
               "windDirectionDeg": 220, "recordedAt": ago(1)}
    r = client.post("/api/ingest/readings", headers={"X-Sensor-Key": key}, json=reading)
    assert r.status_code == 201 and r.json()["quality"] == "Válida"
    saved = client.get(f"/api/sensors/{sid}/readings", headers=auth("admin")).json()
    item = saved["items"][0]
    assert (item["temperatureC"], item["humidityPct"], item["smokePpm"], item["windSpeedKmh"],
            item["windDirectionDeg"]) == (11.5, 72.3, 6.1, 14, 220)
    assert saved["sensor"]["lastReadingAt"] is not None

    dup = client.post("/api/ingest/readings", headers={"X-Sensor-Key": key}, json=reading)
    assert dup.status_code == 409


def test_lote_de_lecturas(client, auth):
    key = create_sensor(client, auth)["ingestKey"]
    batch = {"readings": [{"temperatureC": 10 + i, "humidityPct": 70, "recordedAt": ago(10 - i)} for i in range(5)]}
    r = client.post("/api/ingest/readings", headers={"X-Sensor-Key": key}, json=batch)
    assert r.status_code == 201
    assert [x["quality"] for x in r.json()["results"]] == ["Válida"] * 5


def test_validacion_marca_descartadas_e_inconsistentes(client, auth):
    body = create_sensor(client, auth)
    sid, key = body["item"]["id"], body["ingestKey"]
    h = {"X-Sensor-Key": key}
    assert client.post("/api/ingest/readings", headers=h, json={"temperatureC": 140, "recordedAt": ago(9)}).json()["quality"] == "Descartada"
    assert client.post("/api/ingest/readings", headers=h, json={"temperatureC": 10, "recordedAt": ago(8)}).json()["quality"] == "Válida"
    r = client.post("/api/ingest/readings", headers=h, json={"temperatureC": 40, "recordedAt": ago(7)}).json()
    assert r["quality"] == "Inconsistente" and r["issues"][0]["rule"] == "SALTO_BRUSCO"
    assert r["alert"] is None  # las inconsistentes no llegan al motor de detección

    # HU-05 criterio 3: tres anómalas seguidas marcan el sensor para revisión del administrador
    client.post("/api/ingest/readings", headers=h, json={"humidityPct": 150, "recordedAt": ago(6)})
    client.post("/api/ingest/readings", headers=h, json={"humidityPct": -5, "recordedAt": ago(5)})
    sensor = client.get(f"/api/sensors/{sid}", headers=auth("admin")).json()["item"]
    assert sensor["needsReview"] is True


def test_validador_puro_rechaza_marcas_de_tiempo_imposibles():
    now = datetime.now(timezone.utc)
    assert validate_reading({"temperature_c": 10}, now + timedelta(hours=1), now).quality == "Descartada"
    assert validate_reading({"temperature_c": 10}, now - timedelta(days=2), now).quality == "Descartada"
    assert validate_reading({"temperature_c": 10}, now, now).quality == "Válida"


def test_simulador_usa_claves_de_desarrollo(client):
    r = client.post("/api/ingest/readings", headers=sensor_key("BIO-BRI-01"),
                    json={"temperatureC": 9, "humidityPct": 80, "smokePpm": 4})
    assert r.status_code == 201
