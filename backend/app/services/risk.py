"""HU-06 y HU-12: índice de riesgo de incendio y clasificación por niveles.

En este sprint la "IA" de HU-06 se reemplaza por un índice ponderado y explicable
(decisión de alcance documentada en el README): cada variable aporta 0-100 según
lo cerca que esté de su umbral de alerta y crítico, y se combinan con pesos.
"""
from dataclasses import dataclass, field

WEIGHTS = {"smoke": 0.45, "temperature": 0.30, "humidity": 0.25}
STRONG_WIND_KMH = 30.0


def _rising(value: float, warn: float, crit: float) -> float:
    """0-40 bajo el umbral de alerta, 40-80 entre alerta y crítico, 80-100 sobre el crítico."""
    if value < warn:
        base = warn * 0.5
        return max(0.0, (value - base) / (warn - base) * 40) if warn > base else 0.0
    if value < crit:
        return 40 + (value - warn) / (crit - warn) * 40
    return min(100.0, 80 + (value - crit) / max(crit * 0.5, 1) * 20)


def _falling(value: float, warn: float, crit: float) -> float:
    """Igual que _rising pero para la humedad (más baja = más riesgo)."""
    if value > warn:
        top = min(100.0, warn * 2)
        return max(0.0, (top - value) / (top - warn) * 40) if top > warn else 0.0
    if value > crit:
        return 40 + (warn - value) / (warn - crit) * 40
    return min(100.0, 80 + (crit - value) / max(crit, 1) * 20)


def _level(value, warn, crit, falling=False) -> int:
    if value is None:
        return 0
    if falling:
        return 2 if value <= crit else 1 if value <= warn else 0
    return 2 if value >= crit else 1 if value >= warn else 0


@dataclass
class RiskResult:
    score: float
    severity: str | None
    reasons: list = field(default_factory=list)


def evaluate(reading, zone) -> RiskResult:
    """Calcula el índice (0-100) y la severidad de alerta (None = sin alerta)."""
    parts, reasons = {}, []
    if reading.smoke_ppm is not None:
        parts["smoke"] = _rising(reading.smoke_ppm, zone.smoke_warn, zone.smoke_crit)
    if reading.temperature_c is not None:
        parts["temperature"] = _rising(reading.temperature_c, zone.temp_warn, zone.temp_crit)
    if reading.humidity_pct is not None:
        parts["humidity"] = _falling(reading.humidity_pct, zone.humidity_warn, zone.humidity_crit)
    total_weight = sum(WEIGHTS[k] for k in parts) or 1
    score = sum(parts[k] * WEIGHTS[k] for k in parts) / total_weight

    if reading.wind_speed_kmh is not None and reading.wind_speed_kmh >= STRONG_WIND_KMH:
        score *= 1.1
        reasons.append(f"Agravante: viento fuerte de {reading.wind_speed_kmh:g} km/h.")
    score = round(min(score, 100.0), 1)

    smoke = _level(reading.smoke_ppm, zone.smoke_warn, zone.smoke_crit)
    temp = _level(reading.temperature_c, zone.temp_warn, zone.temp_crit)
    hum = _level(reading.humidity_pct, zone.humidity_warn, zone.humidity_crit, falling=True)
    names = {"humo": smoke, "temperatura": temp, "humedad": hum}
    for name, lvl in names.items():
        if lvl == 2:
            reasons.append(f"{name.capitalize()} supera el umbral crítico de la zona.")
        elif lvl == 1:
            reasons.append(f"{name.capitalize()} supera el umbral de alerta de la zona.")

    if smoke == 2 and (temp == 2 or hum == 2):
        severity = "Crítica"
    elif 2 in names.values():
        severity = "Alta"
    elif sum(1 for lvl in names.values() if lvl >= 1) >= 2:
        severity = "Media"
    else:
        severity = None
    return RiskResult(score, severity, reasons)


def risk_level(score: float | None) -> str:
    """HU-12: nivel de riesgo de una zona según su índice."""
    if score is None:
        return "Sin datos"
    if score >= 75:
        return "Extremo"
    if score >= 50:
        return "Alto"
    if score >= 25:
        return "Moderado"
    return "Bajo"


SEVERITY_ORDER = {"Baja": 1, "Media": 2, "Alta": 3, "Crítica": 4}
