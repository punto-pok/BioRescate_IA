"""HU-06, HU-07, HU-08, HU-09, HU-26 y HU-13."""
import base64

from app.models import Zone
from app.services.risk import evaluate, risk_level
from tests.conftest import ago, sensor_key

FIRE = [  # lecturas que empeoran hasta un foco crítico
    {"temperatureC": 26, "humidityPct": 33, "smokePpm": 85},
    {"temperatureC": 28, "humidityPct": 30, "smokePpm": 100},
    {"temperatureC": 34, "humidityPct": 18, "smokePpm": 170},
]


class R:  # lectura mínima para el evaluador puro
    def __init__(self, t=None, h=None, s=None, w=None):
        self.temperature_c, self.humidity_pct, self.smoke_ppm, self.wind_speed_kmh = t, h, s, w


ZONE = Zone(code="Z", name="Z", latitude=0, longitude=0, temp_warn=25, temp_crit=32, humidity_warn=35,
            humidity_crit=20, smoke_warn=80, smoke_crit=150, cooldown_minutes=30)


def test_evaluador_sin_alerta_en_rango_normal_y_critica_con_humo_y_calor():
    normal = evaluate(R(10, 75, 5, 10), ZONE)
    assert normal.severity is None and risk_level(normal.score) == "Bajo"
    crit = evaluate(R(35, 15, 200, 10), ZONE)
    assert crit.severity == "Crítica" and crit.score >= 75
    assert evaluate(R(10, 75, 160, 10), ZONE).severity == "Alta"
    assert evaluate(R(27, 30, 20, 10), ZONE).severity == "Media"
    windy = evaluate(R(27, 30, 90, 40), ZONE)
    assert any("viento" in r for r in windy.reasons)


def test_foco_genera_alerta_agrupa_y_escala(client, auth):
    h = sensor_key("BIO-OTU-01")
    actions = []
    for i, values in enumerate(FIRE):
        r = client.post("/api/ingest/readings", headers=h, json={**values, "recordedAt": ago(3 - i)})
        assert r.status_code == 201, r.text
        actions.append(r.json()["alert"])
    assert actions[0]["action"] == "created" and actions[0]["severity"] == "Media"
    assert actions[1]["action"] == "grouped" and actions[1]["code"] == actions[0]["code"]
    assert actions[2]["action"] == "escalated" and actions[2]["severity"] == "Crítica"

    alerts = client.get("/api/alerts?status=Pendiente&source=Automática", headers=auth("coord")).json()["items"]
    alert = next(a for a in alerts if a["code"] == actions[0]["code"])
    assert alert["zoneName"] == "Laguna del Otún" and alert["groupedReadings"] == 3
    assert alert["latitude"] and alert["detectedAt"]


def test_reporte_manual_con_foto_y_zona_cercana(client, auth):
    photo = "data:image/png;base64," + base64.b64encode(b"\x89PNG fake image").decode()
    r = client.post("/api/alerts/manual", headers=auth("citizen"), json={
        "latitude": 4.785, "longitude": -75.41, "description": "Humo blanco sobre el borde de la laguna",
        "photo": photo})
    assert r.status_code == 201, r.text
    item = r.json()["item"]
    assert item["source"] == "Manual" and item["zoneName"] == "Laguna del Otún" and item["hasPhoto"]
    full = client.get(f"/api/alerts/{item['id']}", headers=auth("coord")).json()["item"]
    assert full["photo"] == photo


def test_reporte_manual_valida_datos_y_roles(client, auth):
    base = {"latitude": 4.78, "longitude": -75.41, "description": "Humo visible al norte"}
    assert client.post("/api/alerts/manual", headers=auth("analyst"), json=base).status_code == 403
    assert client.post("/api/alerts/manual", headers=auth("brig"), json={**base, "description": "corto"}).status_code == 400
    big = "data:image/jpeg;base64," + base64.b64encode(b"0" * (2 * 1024 * 1024 + 10)).decode()
    assert client.post("/api/alerts/manual", headers=auth("brig"), json={**base, "photo": big}).status_code == 413
    assert client.post("/api/alerts/manual", headers=auth("brig"), json={**base, "photo": "data:text/plain;base64,aGk="}).status_code == 400


def test_confirmar_exige_motivo_abre_incidente_y_no_se_revisa_dos_veces(client, auth):
    r = client.post("/api/alerts/manual", headers=auth("brig"), json={
        "latitude": 4.91, "longitude": -75.35, "description": "Llamas cerca del sendero Brisas", "severity": "Alta"})
    aid = r.json()["item"]["id"]
    assert client.post(f"/api/alerts/{aid}/confirm", headers=auth("brig"), json={"reason": "Verificado en campo"}).status_code == 403
    assert client.post(f"/api/alerts/{aid}/confirm", headers=auth("coord"), json={}).status_code == 400

    r = client.post(f"/api/alerts/{aid}/confirm", headers=auth("coord"), json={"reason": "Dron confirmó llamas activas"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["alert"]["status"] == "Confirmada" and body["incident"]["code"].startswith("INC-")
    again = client.post(f"/api/alerts/{aid}/discard", headers=auth("coord"), json={"reason": "Segunda revisión"})
    assert again.status_code == 409

    logs = client.get("/api/audit?action=ALERT_CONFIRMED", headers=auth("admin")).json()["items"]
    assert logs[0]["details"]["reason"] == "Dron confirmó llamas activas"


def test_descartar_alerta_con_motivo(client, auth):
    aid = client.post("/api/alerts/manual", headers=auth("citizen"), json={
        "latitude": 5.04, "longitude": -75.33, "description": "Columna de humo gris"}).json()["item"]["id"]
    r = client.post(f"/api/alerts/{aid}/discard", headers=auth("admin"), json={"reason": "Quema agrícola controlada"})
    assert r.json()["alert"]["status"] == "Descartada" and r.json()["incident"] is None


def test_ciclo_de_vida_del_incidente_con_bitacora(client, auth):
    r = client.post("/api/incidents", headers=auth("coord"), json={
        "title": "Conato en Páramo de Letras", "zoneCode": "PARAMO-LETRAS", "latitude": 5.04,
        "longitude": -75.33, "severity": "Media"})
    assert r.status_code == 201
    iid = r.json()["item"]["id"]
    client.post(f"/api/incidents/{iid}/status", headers=auth("coord"), json={"status": "En atención", "note": "Brigada en camino"})
    client.post(f"/api/incidents/{iid}/entries", headers=auth("brig"), json={"message": "Llegamos al sitio, 2 focos"})
    early = client.post(f"/api/incidents/{iid}/close", headers=auth("coord"), json={"summary": "Se intenta cerrar antes"})
    assert early.status_code == 409
    skip = client.post(f"/api/incidents/{iid}/status", headers=auth("coord"), json={"status": "Liquidado", "note": "Salto no permitido"})
    assert skip.status_code == 409 and "Controlado" in skip.json()["error"]
    client.post(f"/api/incidents/{iid}/status", headers=auth("coord"), json={"status": "Controlado", "note": "Focos extinguidos"})
    client.post(f"/api/incidents/{iid}/status", headers=auth("coord"), json={"status": "Liquidado", "note": "Sin puntos calientes"})
    r = client.post(f"/api/incidents/{iid}/close", headers=auth("coord"), json={"summary": "Controlado sin heridos, 0,5 ha afectadas"})
    assert r.json()["item"]["status"] == "Cerrado"
    types = [e["type"] for e in r.json()["item"]["entries"]]
    assert types == ["APERTURA", "ESTADO", "NOTA", "ESTADO", "ESTADO", "CIERRE"]
    assert client.post(f"/api/incidents/{iid}/entries", headers=auth("brig"), json={"message": "tarde"}).status_code == 409


def test_mapa_geojson_con_capas_y_filtro_ciudadano(client, auth):
    data = client.get("/api/map/overview", headers=auth("coord")).json()
    assert data["type"] == "FeatureCollection"
    layers = {f["properties"]["layer"] for f in data["features"]}
    assert {"sensors", "zones", "alerts", "incidents", "perimeters"} <= layers
    perimeter = next(f for f in data["features"] if f["properties"]["layer"] == "perimeters")
    ring = perimeter["geometry"]["coordinates"][0]
    assert perimeter["geometry"]["type"] == "Polygon" and ring[0] == ring[-1]

    only = client.get("/api/map/overview?layers=zones", headers=auth("coord")).json()
    assert {f["properties"]["layer"] for f in only["features"]} == {"zones"}
    assert client.get("/api/map/overview?layers=volcanes", headers=auth("coord")).status_code == 400
    citizen = client.get("/api/map/overview", headers=auth("citizen")).json()
    assert "sensors" not in citizen["layers"]


def test_zonas_clasificadas_por_riesgo(client, auth):
    client.post("/api/ingest/readings", headers=sensor_key("BIO-BRI-01"),
                json={"temperatureC": 8, "humidityPct": 82, "smokePpm": 3, "recordedAt": ago(1)})
    zones = {z["zoneCode"]: z for z in client.get("/api/zones/risk", headers=auth("analyst")).json()["items"]}
    assert zones["LAGUNA-OTUN"]["riskLevel"] in ("Alto", "Extremo")
    assert zones["PNN-NEVADOS-BRISAS"]["riskLevel"] == "Bajo"


def test_tablero_de_control(client, auth):
    d = client.get("/api/dashboard", headers=auth("analyst")).json()
    assert d["sensors"]["total"] >= 3
    assert d["alerts"]["byStatus"].get("Confirmada", 0) >= 1
    assert len(d["zones"]) == 3 and d["latestAlerts"]
