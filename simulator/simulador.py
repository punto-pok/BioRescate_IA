"""Simulador de sensores IoT de BioRescate AI (HU-02).

Envía lecturas periódicas al endpoint de ingesta usando las claves de desarrollo
de los sensores semilla. Sin dependencias externas.

Uso:
  python simulador.py normal     --intervalo 2 --cantidad 10
  python simulador.py anomalo    --intervalo 2 --cantidad 5
  python simulador.py incendio   --intervalo 2 --cantidad 8 --sensor BIO-OTU-01
"""
import argparse
import json
import random
import ssl
import sys
import time
import urllib.error
import urllib.request
from urllib.parse import urlparse
from datetime import datetime, timezone

SENSORES = ["BIO-BRI-01", "BIO-LET-01", "BIO-OTU-01"]
BASE = {"temperatureC": 9.0, "humidityPct": 78.0, "smokePpm": 6.0, "windSpeedKmh": 12.0, "windDirectionDeg": 200.0}



def tls_context(url: str) -> ssl.SSLContext | None:
    """HU-37: la API solo acepta HTTPS con TLS 1.3. En local el certificado es autofirmado,
    así que solo para localhost se acepta sin verificar la autoridad emisora."""
    if not url.startswith("https"):
        return None
    ctx = ssl.create_default_context()
    ctx.minimum_version = ssl.TLSVersion.TLSv1_3
    if urlparse(url).hostname in ("127.0.0.1", "localhost"):
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
    return ctx

def clave(codigo: str) -> str:
    return f"dev-{codigo.lower()}"


def lectura_normal() -> dict:
    return {
        "temperatureC": round(BASE["temperatureC"] + random.uniform(-1.5, 1.5), 1),
        "humidityPct": round(BASE["humidityPct"] + random.uniform(-4, 4), 1),
        "smokePpm": round(BASE["smokePpm"] + random.uniform(-2, 3), 1),
        "windSpeedKmh": round(BASE["windSpeedKmh"] + random.uniform(-4, 6), 1),
        "windDirectionDeg": round(random.uniform(150, 250)),
    }


def lectura_incendio(paso: int, total: int) -> dict:
    avance = min(1.0, (paso + 1) / max(total * 0.7, 1))
    return {
        "temperatureC": round(18 + 20 * avance + random.uniform(-0.5, 0.5), 1),
        "humidityPct": round(45 - 32 * avance + random.uniform(-1, 1), 1),
        "smokePpm": round(60 + 160 * avance + random.uniform(-5, 5), 1),
        "windSpeedKmh": round(15 + 25 * avance, 1),
        "windDirectionDeg": 230,
    }


def lectura_anomala(paso: int) -> dict:
    lectura = lectura_normal()
    if paso % 2 == 0:
        lectura["temperatureC"] = 140.0          # fuera de rango físico -> Descartada
    else:
        lectura["temperatureC"] = BASE["temperatureC"] + 30  # salto brusco -> Inconsistente
    return lectura


def enviar(url: str, codigo: str, lectura: dict) -> str:
    lectura = {**lectura, "recordedAt": datetime.now(timezone.utc).isoformat()}
    req = urllib.request.Request(
        f"{url}/api/ingest/readings", data=json.dumps(lectura).encode(), method="POST",
        headers={"Content-Type": "application/json", "X-Sensor-Key": clave(codigo)},
    )
    try:
        with urllib.request.urlopen(req, timeout=10, context=tls_context(url)) as resp:
            body = json.loads(resp.read())
            texto = f"{resp.status} {body['quality']}"
            if body.get("alert"):
                a = body["alert"]
                etiqueta = {"created": "NUEVA", "grouped": "agrupada", "escalated": "ESCALADA"}[a["action"]]
                texto += f"  ->  ALERTA {a['code']} {a['severity']} ({etiqueta})"
            return texto
    except urllib.error.HTTPError as err:
        return f"{err.code} {json.loads(err.read()).get('error')}"
    except urllib.error.URLError as err:
        return f"sin conexión con la API ({err.reason})"


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # acentos y ° en la consola de Windows
    p = argparse.ArgumentParser(description="Simulador de sensores de BioRescate AI")
    p.add_argument("escenario", choices=["normal", "anomalo", "incendio"])
    p.add_argument("--intervalo", type=float, default=5, help="segundos entre envíos")
    p.add_argument("--cantidad", type=int, default=10, help="número de rondas")
    p.add_argument("--sensor", default="BIO-OTU-01", help="sensor afectado en 'incendio' y 'anomalo'")
    p.add_argument("--url", default="https://127.0.0.1:8000")
    args = p.parse_args()

    print(f"Escenario '{args.escenario}' · {args.cantidad} rondas cada {args.intervalo}s · API {args.url}")
    for paso in range(args.cantidad):
        for codigo in SENSORES:
            if args.escenario == "incendio" and codigo == args.sensor:
                lectura = lectura_incendio(paso, args.cantidad)
            elif args.escenario == "anomalo" and codigo == args.sensor:
                lectura = lectura_anomala(paso)
            else:
                lectura = lectura_normal()
            hora = datetime.now().strftime("%H:%M:%S")
            resultado = enviar(args.url, codigo, lectura)
            print(f"[{hora}] {codigo}  T={lectura['temperatureC']}°C  H={lectura['humidityPct']}%  "
                  f"Humo={lectura['smokePpm']}ppm  ->  {resultado}")
        if paso < args.cantidad - 1:
            time.sleep(args.intervalo)


if __name__ == "__main__":
    main()
