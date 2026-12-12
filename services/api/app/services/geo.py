"""Geometry helpers + bundled geography (places, facilities, hazard zones)."""

from __future__ import annotations

import json
import math
from functools import lru_cache
from typing import Any

from app.core.config import get_settings

EARTH_R = 6371008.8


def haversine_m(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_R * math.asin(min(1.0, math.sqrt(a)))


def _in_ring(lng: float, lat: float, ring: list[list[float]]) -> bool:
    inside = False
    j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i][0], ring[i][1]
        xj, yj = ring[j][0], ring[j][1]
        if (yi > lat) != (yj > lat) and lng < (xj - xi) * (lat - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def point_in_polygon(lat: float, lng: float, rings: list[list[list[float]]]) -> bool:
    if not rings or not _in_ring(lng, lat, rings[0]):
        return False
    return not any(_in_ring(lng, lat, hole) for hole in rings[1:])


def polygons_of(geom: Any) -> list[list[list[list[float]]]]:
    """GeoJSON Polygon / MultiPolygon / raw rings -> list of polygons (each a list of rings)."""
    if not geom:
        return []
    if isinstance(geom, list):
        return [geom]
    if geom.get("type") == "Polygon":
        return [geom["coordinates"]]
    if geom.get("type") == "MultiPolygon":
        return list(geom["coordinates"])
    return []


def point_in_geometry(lat: float, lng: float, geom: Any) -> bool:
    return any(point_in_polygon(lat, lng, p) for p in polygons_of(geom))


def bbox_of(geom: Any) -> tuple[float, float, float, float]:
    s, w, n, e = 90.0, 180.0, -90.0, -180.0
    for poly in polygons_of(geom):
        for ring in poly:
            for lng, lat in (pt[:2] for pt in ring):
                s, n, w, e = min(s, lat), max(n, lat), min(w, lng), max(e, lng)
    return s, w, n, e


def point_segment_distance_m(plat: float, plng: float, alat: float, alng: float, blat: float, blng: float) -> float:
    kx = 111320 * math.cos(math.radians(plat))
    ky = 110540
    ax, ay = (alng - plng) * kx, (alat - plat) * ky
    bx, by = (blng - plng) * kx, (blat - plat) * ky
    dx, dy = bx - ax, by - ay
    len2 = dx * dx + dy * dy
    t = 0.0 if len2 == 0 else max(0.0, min(1.0, -(ax * dx + ay * dy) / len2))
    return math.hypot(ax + t * dx, ay + t * dy)


def valid_lat_lng(lat: Any, lng: Any) -> bool:
    return isinstance(lat, (int, float)) and isinstance(lng, (int, float)) and -90 <= lat <= 90 and -180 <= lng <= 180


def coarsen(v: float | None, decimals: int = 3) -> float | None:
    return None if v is None else round(v, decimals)


# ------------------------------------------------------------------ bundled data
def _load(rel: str) -> Any:
    path = get_settings().data_path / rel
    return json.loads(path.read_text(encoding="utf-8"))


@lru_cache
def places() -> list[dict[str, Any]]:
    return [p for p in _load("maps/places.json")["places"] if p["kind"] != "city"]


@lru_cache
def facilities_data() -> list[dict[str, Any]]:
    return list(_load("maps/facilities.json")["facilities"])


@lru_cache
def demo_hazard_zones() -> list[dict[str, Any]]:
    return list(_load("demo/hazard_zones.json")["features"])


@lru_cache
def scenario() -> dict[str, Any]:
    return dict(_load("demo/scenario_chandigarh_flood.json"))


@lru_cache
def lexicon() -> dict[str, Any]:
    return dict(_load("rules/lexicon.json"))


@lru_cache
def triage_rules() -> dict[str, Any]:
    return dict(_load("rules/triage.json"))


def nearest_place(lat: float, lng: float) -> dict[str, Any] | None:
    best, best_d = None, float("inf")
    for p in places():
        d = (p["lat"] - lat) ** 2 + ((p["lng"] - lng) * 0.86) ** 2
        if d < best_d:
            best, best_d = p, d
    return best


def area_name(lat: float | None, lng: float | None) -> str | None:
    if lat is None or lng is None:
        return None
    p = nearest_place(lat, lng)
    if not p:
        return None
    return p["name"] if p["city"] == "Chandigarh" else f"{p['name']}, {p['city']}"
