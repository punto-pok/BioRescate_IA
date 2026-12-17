"""Utilidades geográficas para GeoJSON (RFC 7946: coordenadas [longitud, latitud])."""
import math

EARTH_RADIUS_KM = 6371.0


def distance_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def point(lat: float, lng: float) -> dict:
    return {"type": "Point", "coordinates": [round(lng, 6), round(lat, 6)]}


def circle(lat: float, lng: float, radius_km: float, steps: int = 32) -> dict:
    """Polígono aproximado de un círculo (anillo cerrado)."""
    ring = []
    for i in range(steps + 1):
        angle = 2 * math.pi * (i % steps) / steps
        dlat = (radius_km / EARTH_RADIUS_KM) * math.cos(angle)
        dlng = (radius_km / EARTH_RADIUS_KM) * math.sin(angle) / math.cos(math.radians(lat))
        ring.append([round(lng + math.degrees(dlng), 6), round(lat + math.degrees(dlat), 6)])
    return {"type": "Polygon", "coordinates": [ring]}
