"""HU-05: validación de lecturas (función pura, sin base de datos).

Resultado:
  Descartada    -> valor fuera de rango físico o marca de tiempo imposible.
  Inconsistente -> salto brusco frente a la lectura válida anterior del mismo sensor.
  Válida        -> apta para el motor de detección (HU-06).
"""
from dataclasses import dataclass, field
from datetime import datetime, timedelta

PHYSICAL_RANGES = {
    "temperature_c": (-30.0, 85.0, "temperatura (°C)"),
    "humidity_pct": (0.0, 100.0, "humedad relativa (%)"),
    "smoke_ppm": (0.0, 10000.0, "humo (ppm)"),
    "wind_speed_kmh": (0.0, 250.0, "velocidad del viento (km/h)"),
    "wind_direction_deg": (0.0, 360.0, "dirección del viento (°)"),
}
MAX_JUMPS = {"temperature_c": 15.0, "humidity_pct": 40.0}
JUMP_WINDOW = timedelta(minutes=15)
MAX_FUTURE_SKEW = timedelta(minutes=5)
MAX_AGE = timedelta(hours=24)


@dataclass
class ValidationResult:
    quality: str
    issues: list = field(default_factory=list)


def validate_reading(values: dict, recorded_at: datetime, now: datetime, previous=None) -> ValidationResult:
    """`values` usa claves snake_case; `previous` es la lectura Válida anterior (o None)."""
    issues = []
    quality = "Válida"

    for name, (low, high, label) in PHYSICAL_RANGES.items():
        v = values.get(name)
        if v is not None and not (low <= v <= high):
            issues.append({"field": name, "rule": "RANGO_FISICO",
                           "message": f"Valor de {label} fuera de rango físico [{low:g}, {high:g}]: {v:g}."})
            quality = "Descartada"

    if recorded_at - now > MAX_FUTURE_SKEW:
        issues.append({"field": "recorded_at", "rule": "MARCA_FUTURA",
                       "message": "La marca de tiempo está más de 5 minutos en el futuro."})
        quality = "Descartada"
    elif now - recorded_at > MAX_AGE:
        issues.append({"field": "recorded_at", "rule": "MARCA_ANTIGUA",
                       "message": "La lectura tiene más de 24 horas de antigüedad."})
        quality = "Descartada"

    if quality == "Válida" and previous is not None and abs(recorded_at - previous.recorded_at) <= JUMP_WINDOW:
        for name, max_jump in MAX_JUMPS.items():
            cur, prev = values.get(name), getattr(previous, name)
            if cur is None or prev is None:
                continue
            delta = abs(cur - prev)
            if delta > max_jump:
                label = PHYSICAL_RANGES[name][2]
                issues.append({"field": name, "rule": "SALTO_BRUSCO",
                               "message": f"Cambio de {delta:.1f} en {label} frente a la lectura anterior "
                                          f"(máximo {max_jump:g} en 15 min)."})
                quality = "Inconsistente"

    return ValidationResult(quality, issues)
