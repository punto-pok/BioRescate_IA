"""HU-30: configurar umbrales, intervalos y alertas por zona."""
from tests.conftest import ago, unique

CONFIG = {"tempWarn": 24, "tempCrit": 31, "humidityWarn": 40, "humidityCrit": 22, "smokeWarn": 70,
          "smokeCrit": 140, "cooldownMinutes": 20, "autoAlerts": True, "reportIntervalSec": 120}


def test_analista_configura_umbrales_e_intervalo_y_queda_auditado(client, auth):
    r = client.put("/api/zones/LAGUNA-OTUN/config", headers=auth("analyst"), json=CONFIG)
    assert r.status_code == 200, r.text
    item = r.json()["item"]
    assert item["thresholds"]["tempCrit"] == 31 and item["cooldownMinutes"] == 20
    assert item["sensors"] and all(s["reportIntervalSec"] == 120 for s in item["sensors"])

    zones = client.get("/api/zones", headers=auth("analyst")).json()["items"]
    assert next(z for z in zones if z["code"] == "LAGUNA-OTUN")["thresholds"]["smokeWarn"] == 70

    logs = client.get("/api/audit?action=ZONE_CONFIG_UPDATED", headers=auth("admin")).json()["items"]
    assert logs and logs[0]["details"]["cambios"]["temp_crit"] == {"antes": 32.0, "despues": 31.0}


def test_umbrales_incoherentes_o_rol_sin_permiso_se_rechazan(client, auth):
    bad = {**CONFIG, "tempWarn": 35}
    r = client.put("/api/zones/LAGUNA-OTUN/config", headers=auth("analyst"), json=bad)
    assert r.status_code == 400 and "temperatura" in r.json()["error"]
    r = client.put("/api/zones/LAGUNA-OTUN/config", headers=auth("analyst"), json={**CONFIG, "humidityWarn": 10})
    assert r.status_code == 400 and "humedad" in r.json()["error"]
    assert client.put("/api/zones/LAGUNA-OTUN/config", headers=auth("coord"), json=CONFIG).status_code == 403
    assert client.put("/api/zones/NO-EXISTE/config", headers=auth("admin"), json=CONFIG).status_code == 404


def test_zona_con_alertas_apagadas_calcula_riesgo_sin_generar_alerta(client, auth):
    r = client.post("/api/sensors", headers=auth("admin"), json={
        "code": unique("BIO-T"), "name": "Sensor de prueba HU-30", "sensorType": "Multiparámetro",
        "zoneCode": "PARAMO-LETRAS", "latitude": 5.04, "longitude": -75.33, "reportIntervalSec": 60})
    assert r.status_code == 201, r.text
    key = {"X-Sensor-Key": r.json()["ingestKey"]}
    off = {**CONFIG, "autoAlerts": False}
    del off["reportIntervalSec"]
    assert client.put("/api/zones/PARAMO-LETRAS/config", headers=auth("admin"), json=off).status_code == 200

    r = client.post("/api/ingest/readings", headers=key,
                    json={"temperatureC": 36, "humidityPct": 12, "smokePpm": 220, "recordedAt": ago(1)})
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["riskScore"] >= 75 and body["alert"] is None
