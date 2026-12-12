"""Build the offline demo geography for the Chandigarh / Mohali / Panchkula tricity.

Fetches OpenStreetMap data through the public Overpass API (with mirror fallback,
raw responses cached under ``data/maps/raw``), then writes compact, offline-first
artefacts:

* ``data/maps/road_graph.json``   routable graph used by every A* router
                                  (backend Python, command center + mobile TS).
* ``data/maps/basemap.json``   roads + waterways for an offline basemap
                                  (no tile server required).
* ``data/maps/places.json``       named sectors / localities (centroids + city).
* ``data/maps/facilities.json``   hospitals, fire and police stations.
* ``data/demo/hazard_zones.json`` SYNTHETIC flood-hazard corridors produced by
                                  buffering the real drainage channels (Sukhna Choe,
                                  N-Choe / Leisure Valley, Ghaggar). The hazard
                                  extent is invented for the demo; the channels are real.

Geography (c) OpenStreetMap contributors, ODbL 1.0.
The outputs are committed so the application never needs the network for geography.

Usage:  python scripts/build_geodata.py [--refresh]
Needs:  shapely (data-prep only, see scripts/requirements.txt)
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import re
import sys
import time
import urllib.parse
import urllib.request
from collections import defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
MAPS = ROOT / "data" / "maps"
DEMO = ROOT / "data" / "demo"
RAW = MAPS / "raw"

BBOX = (30.645, 76.665, 30.795, 76.895)  # south, west, north, east
MIRRORS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
]
UA = "DisasterOS-demo-databuild/0.1 (hackathon prototype; one-off offline data prep)"
ATTRIBUTION = "© OpenStreetMap contributors (ODbL 1.0)"

ROAD_SPEED_KPH = {
    "motorway": 80,
    "trunk": 60,
    "primary": 50,
    "secondary": 40,
    "tertiary": 30,
    "motorway_link": 40,
    "trunk_link": 35,
    "primary_link": 30,
    "secondary_link": 30,
    "tertiary_link": 25,
}
CLASSES = list(ROAD_SPEED_KPH)

_BB = ",".join(str(v) for v in BBOX)
QUERIES = {
    "roads": f'[out:json][timeout:180];way["highway"~"^(motorway|trunk|primary|secondary|tertiary)(_link)?$"]({_BB});out body geom;',
    "places": f'[out:json][timeout:120];node["place"~"^(suburb|neighbourhood|quarter|village|town|city)$"]({_BB});out body;',
    "facilities": f'[out:json][timeout:120];nwr["amenity"~"^(hospital|fire_station|police)$"]({_BB});out center tags;',
    "water": f'[out:json][timeout:180];(way["waterway"~"^(river|stream|canal)$"]({_BB});way["natural"="water"]["name"]({_BB}););out body geom;',
}

# Real OSM way ids of the drainage channels used to derive synthetic hazard zones.
SUKHNA_CHOE = 129573752  # mapped as canal: Sukhna Lake regulator -> Kishangarh -> Zirakpur
N_CHOE = [129020014, 129779631]  # Leisure Valley choe (Sectors 10/16 -> 23/36/42/53)
GHAGGAR = 165931477

LAT0 = 30.72
KX = 111320.0 * math.cos(math.radians(LAT0))
KY = 110540.0


def fetch(name: str, refresh: bool) -> dict[str, Any]:
    RAW.mkdir(parents=True, exist_ok=True)
    cache = RAW / f"{name}.json"
    if cache.exists() and not refresh:
        return json.loads(cache.read_text(encoding="utf-8"))
    body = urllib.parse.urlencode({"data": QUERIES[name]}).encode()
    last_err: Exception | None = None
    for attempt in range(3):
        for url in MIRRORS:
            try:
                req = urllib.request.Request(url, data=body, headers={"User-Agent": UA})  # noqa: S310
                with urllib.request.urlopen(req, timeout=200) as resp:  # noqa: S310 - constant https Overpass mirrors
                    raw = resp.read().decode("utf-8")
                data = json.loads(raw)
                cache.write_text(raw, encoding="utf-8")
                print(f"[geodata] {name}: {len(data.get('elements', []))} elements from {url}")
                return data
            except Exception as exc:
                last_err = exc
                print(f"[geodata] {name}: {url} failed ({exc})", file=sys.stderr)
        time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"all Overpass mirrors failed for {name}: {last_err}")


def haversine_m(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371008.8
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def simplify(points: list[tuple[float, float]], tol_m: float) -> list[tuple[float, float]]:
    """Douglas-Peucker on (lat, lng) points in a local metric projection."""
    if len(points) <= 2:
        return points
    xy = [(p[1] * KX, p[0] * KY) for p in points]
    keep = [False] * len(points)
    keep[0] = keep[-1] = True
    stack = [(0, len(points) - 1)]
    while stack:
        i, j = stack.pop()
        if j <= i + 1:
            continue
        ax, ay = xy[i]
        bx, by = xy[j]
        dx, dy = bx - ax, by - ay
        norm = math.hypot(dx, dy) or 1e-9
        best, idx = -1.0, -1
        for k in range(i + 1, j):
            px, py = xy[k]
            d = abs(dy * px - dx * py + bx * ay - by * ax) / norm
            if d > best:
                best, idx = d, k
        if best > tol_m:
            keep[idx] = True
            stack.extend([(i, idx), (idx, j)])
    return [p for p, k in zip(points, keep, strict=True) if k]


# ---------------------------------------------------------------- places
def classify_city(name: str, lat: float, lng: float, place: str) -> str:
    if place == "city":
        return name
    if name == "Zirakpur" or (lat < 30.668 and 76.79 < lng < 76.84):
        return "Zirakpur"
    m = re.match(r"Sector (\d+)", name)
    if lng >= 76.835:
        return "Panchkula"
    if m and int(m.group(1)) >= 57:
        return "Mohali"
    if lng < 76.735 and lat < 30.75:
        return "Mohali"
    return "Chandigarh"


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


# Well-known localities that have no OSM place node in the bounding box (approximate centres).
MANUAL_PLACES = [
    {"name": "Manimajra", "city": "Chandigarh", "lat": 30.7178, "lng": 76.8375},
    {"name": "Industrial Area Phase 1", "city": "Chandigarh", "lat": 30.7055, "lng": 76.8005},
]


def build_places(raw: dict[str, Any]) -> list[dict[str, Any]]:
    prefix = {"Chandigarh": "chd", "Mohali": "moh", "Panchkula": "pkl", "Zirakpur": "zkp"}
    out: list[dict[str, Any]] = [
        {
            "id": f"{prefix[p['city']]}-{slug(p['name'])}",
            "name": p["name"],
            "city": p["city"],
            "kind": "locality",
            "lat": p["lat"],
            "lng": p["lng"],
            "source": "manual (approximate)",
        }
        for p in MANUAL_PLACES
    ]
    used: set[str] = {p["id"] for p in out}
    for e in raw["elements"]:
        tags = e.get("tags", {})
        name = tags.get("name")
        if not name:
            continue
        place = tags.get("place", "")
        city = classify_city(name, e["lat"], e["lon"], place)
        pid = f"{prefix.get(city, 'tri')}-{slug(name)}"
        if pid in used:
            continue
        used.add(pid)
        out.append(
            {
                "id": pid,
                "name": name,
                "city": city,
                "kind": "city"
                if place in ("city", "town")
                else ("sector" if name.startswith("Sector") else "locality"),
                "lat": round(e["lat"], 5),
                "lng": round(e["lon"], 5),
            }
        )
    out.sort(key=lambda p: (p["city"], p["name"]))
    return out


def nearest_place(places: list[dict[str, Any]], lat: float, lng: float) -> dict[str, Any]:
    cand = [p for p in places if p["kind"] != "city"]
    return min(cand, key=lambda p: (p["lat"] - lat) ** 2 + ((p["lng"] - lng) * 0.86) ** 2)


# ---------------------------------------------------------------- facilities
EXCLUDE_HOSPITAL = re.compile(
    r"eye|dental|cosmetic|pet|fertility|homeo|ayurved|physio|skin|clinic|laborator|diaries|engineer|opd|"
    r"gynae|kidney|urostone|sculpt|ivy health|herbs|polyclinic|poly clinic|maternit|psychiat|dispe?sary|centre$",
    re.I,
)


def build_facilities(raw: dict[str, Any], places: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for e in raw["elements"]:
        tags = e.get("tags", {})
        kind = tags.get("amenity")
        lat = e.get("lat") or e.get("center", {}).get("lat")
        lng = e.get("lon") or e.get("center", {}).get("lon")
        if lat is None or lng is None:
            continue
        name = tags.get("name") or ""
        area = nearest_place(places, lat, lng)
        if kind == "hospital":
            if not name or EXCLUDE_HOSPITAL.search(name):
                continue
        elif kind == "fire_station":
            name = name if name and not name.startswith("Sector") else f"Fire Station near {area['name']}"
        elif kind == "police":
            name = name or f"Police Post near {area['name']}"
        key = f"{kind}:{name}"
        if key in seen:
            continue
        seen.add(key)
        out.append(
            {
                "id": f"{ {'hospital': 'HSP', 'fire_station': 'FIRE', 'police': 'POL'}[kind] }-{e['type'][0]}{e['id']}",
                "kind": kind,
                "name": name,
                "lat": round(lat, 5),
                "lng": round(lng, 5),
                "area": area["name"],
                "city": area["city"],
                "osmId": f"{e['type']}/{e['id']}",
            }
        )
    return out


# ---------------------------------------------------------------- road graph
def build_graph(raw: dict[str, Any], places: list[dict[str, Any]]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    ways = [
        e
        for e in raw["elements"]
        if e["type"] == "way" and "geometry" in e and e.get("tags", {}).get("highway") in ROAD_SPEED_KPH
    ]
    coord: dict[int, tuple[float, float]] = {}
    usage: dict[int, int] = defaultdict(int)
    for w in ways:
        for nid, g in zip(w["nodes"], w["geometry"], strict=False):
            if g:
                coord[nid] = (g["lat"], g["lon"])
        last = len(w["nodes"]) - 1
        for i, nid in enumerate(w["nodes"]):
            usage[nid] += 2 if i in (0, last) else 1

    segments: list[tuple[int, int, float, int, int, str, list[tuple[float, float]]]] = []
    features: list[dict[str, Any]] = []
    for w in ways:
        tags = w["tags"]
        hw = tags["highway"]
        name = tags.get("name") or tags.get("ref") or ""
        if re.fullmatch(r"(Junc|Junci|Junt)\w*.*|edge \d+|Underpass", name):
            name = ""
        nodes = [n for n in w["nodes"] if n in coord]
        if len(nodes) < 2:
            continue
        start = 0
        for i in range(1, len(nodes)):
            if usage[nodes[i]] >= 2 or i == len(nodes) - 1:
                seg = nodes[start : i + 1]
                pts = [coord[n] for n in seg]
                length = sum(haversine_m(*pts[k], *pts[k + 1]) for k in range(len(pts) - 1))
                if length > 0.5:
                    segments.append(
                        (seg[0], seg[-1], length, ROAD_SPEED_KPH[hw], CLASSES.index(hw), name, simplify(pts, 10.0))
                    )
                start = i
        line = simplify([coord[n] for n in nodes], 8.0)
        features.append(
            {
                "type": "Feature",
                "properties": {"layer": "road", "class": hw, "name": name},
                "geometry": {"type": "LineString", "coordinates": [[round(p[1], 5), round(p[0], 5)] for p in line]},
            }
        )

    # Largest connected component only: every graph node must be reachable.
    adj: dict[int, set[int]] = defaultdict(set)
    for a, b, *_ in segments:
        adj[a].add(b)
        adj[b].add(a)
    seen: set[int] = set()
    best: set[int] = set()
    for s in adj:
        if s in seen:
            continue
        comp, stack = {s}, [s]
        while stack:
            cur = stack.pop()
            for nb in adj[cur]:
                if nb not in comp:
                    comp.add(nb)
                    stack.append(nb)
        seen |= comp
        if len(comp) > len(best):
            best = comp

    node_ids = sorted(best)
    index = {nid: i for i, nid in enumerate(node_ids)}
    names: list[str] = []
    name_idx: dict[str, int] = {}

    def intern(n: str) -> int:
        if n not in name_idx:
            name_idx[n] = len(names)
            names.append(n)
        return name_idx[n]

    edges: list[list[Any]] = []
    dedupe: set[tuple[int, int, int]] = set()
    for a, b, length, speed, cls, name, pts in segments:
        if a not in index or b not in index or a == b:
            continue
        ia, ib = index[a], index[b]
        key = (min(ia, ib), max(ia, ib), round(length))
        if key in dedupe:
            continue
        dedupe.add(key)
        if not name:
            mid = pts[len(pts) // 2]
            name = f"Road near {nearest_place(places, mid[0], mid[1])['name']}"
        inner = [v for p in pts[1:-1] for v in (round(p[0], 5), round(p[1], 5))]
        edges.append([ia, ib, round(length, 1), speed, cls, intern(name), inner])

    graph = {
        "version": "osm-" + dt.date.today().strftime("%Y%m%d"),
        "attribution": ATTRIBUTION,
        "bbox": list(BBOX),
        "classes": CLASSES,
        "names": names,
        "nodes": [[round(coord[n][0], 6), round(coord[n][1], 6)] for n in node_ids],
        "edges": edges,
        "format": "edges: [fromNodeIdx, toNodeIdx, lengthM, speedKph, classIdx, nameIdx, [lat,lng,...inner points]]; "
        "all edges are traversable in both directions (emergency routing ignores one-way restrictions)",
    }
    return graph, features


# ---------------------------------------------------------------- water + hazards
def water_features(raw: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[int, list[tuple[float, float]]]]:
    feats: list[dict[str, Any]] = []
    geoms: dict[int, list[tuple[float, float]]] = {}
    labels = {SUKHNA_CHOE: "Sukhna Choe", GHAGGAR: "Ghaggar River", **{w: "N-Choe (Leisure Valley)" for w in N_CHOE}}
    for e in raw["elements"]:
        g = e.get("geometry") or []
        pts = [(p["lat"], p["lon"]) for p in g if p]
        if len(pts) < 2:
            continue
        geoms[e["id"]] = pts
        tags = e.get("tags", {})
        name = labels.get(e["id"], tags.get("name", ""))
        simple = simplify(pts, 10.0)
        coords = [[round(p[1], 5), round(p[0], 5)] for p in simple]
        if tags.get("natural") == "water":
            if coords[0] != coords[-1]:
                coords.append(coords[0])
            if len(coords) >= 4:
                feats.append(
                    {
                        "type": "Feature",
                        "properties": {"layer": "water", "name": name},
                        "geometry": {"type": "Polygon", "coordinates": [coords]},
                    }
                )
        else:
            feats.append(
                {
                    "type": "Feature",
                    "properties": {"layer": "waterway", "class": tags.get("waterway"), "name": name},
                    "geometry": {"type": "LineString", "coordinates": coords},
                }
            )
    return feats, geoms


def buffer_zone(
    lines: list[list[tuple[float, float]]],
    metres: float,
    lat_min: float,
    lat_max: float,
    lng_min: float = -180,
    lng_max: float = 180,
) -> dict[str, Any]:
    from shapely.geometry import LineString, box, mapping
    from shapely.ops import transform, unary_union

    def to_m(x: float, y: float, z: float | None = None) -> tuple[float, float]:
        return (x * KX, y * KY)

    def to_deg(x: float, y: float, z: float | None = None) -> tuple[float, float]:
        return (x / KX, y / KY)

    clip = transform(to_m, box(lng_min, lat_min, lng_max, lat_max))
    parts = [transform(to_m, LineString([(p[1], p[0]) for p in ln])).intersection(clip) for ln in lines]
    merged = unary_union([p.buffer(metres, quad_segs=4) for p in parts if not p.is_empty])
    simple = transform(to_deg, merged.simplify(12.0))
    geo = mapping(simple)

    def rnd(obj: Any) -> Any:
        if isinstance(obj, (list, tuple)):
            if obj and isinstance(obj[0], (int, float)):
                return [round(obj[0], 5), round(obj[1], 5)]
            return [rnd(o) for o in obj]
        return obj

    return {"type": geo["type"], "coordinates": rnd(geo["coordinates"])}


def build_hazards(geoms: dict[int, list[tuple[float, float]]]) -> dict[str, Any]:
    zones = [
        {
            "id": "HZ-SUKHNA-CHOE",
            "name": "Sukhna Choe overflow corridor (DEMO)",
            "hazardType": "FLOOD",
            "severity": "SEVERE",
            "description": "SYNTHETIC: 300 m corridor either side of the Sukhna Choe from Kishangarh to Zirakpur "
            "after (simulated) opening of the Sukhna Lake floodgates.",
            "geometry": buffer_zone([geoms[SUKHNA_CHOE]], 300, 30.662, 30.736),
        },
        {
            "id": "HZ-N-CHOE",
            "name": "N-Choe / Leisure Valley waterlogging (DEMO)",
            "hazardType": "FLOOD",
            "severity": "MODERATE",
            "description": "SYNTHETIC: 170 m band along the N-Choe through Leisure Valley (Sectors 16, 23, 36, 42, 53).",
            "geometry": buffer_zone([geoms[w] for w in N_CHOE if w in geoms], 170, 30.700, 30.753),
        },
        {
            "id": "HZ-GHAGGAR",
            "name": "Ghaggar river low-lying banks (DEMO)",
            "hazardType": "FLOOD",
            "severity": "SEVERE",
            "description": "SYNTHETIC: 450 m band along the Ghaggar through Panchkula / Zirakpur.",
            "geometry": buffer_zone([geoms[GHAGGAR]], 450, BBOX[0], BBOX[2], BBOX[1], BBOX[3]),
        },
    ]
    return {
        "type": "FeatureCollection",
        "properties": {
            "synthetic": True,
            "note": "Hazard extents are invented for the demo; channel alignments are from OSM.",
        },
        "features": [
            {
                "type": "Feature",
                "id": z["id"],
                "properties": {k: v for k, v in z.items() if k != "geometry"},
                "geometry": z["geometry"],
            }
            for z in zones
        ],
    }


def write_json(path: Path, obj: Any, pretty: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(obj, ensure_ascii=False, indent=1 if pretty else None, separators=None if pretty else (",", ":"))
    path.write_text(text + "\n", encoding="utf-8")
    print(f"[geodata] wrote {path.relative_to(ROOT)} ({path.stat().st_size / 1024:.0f} KiB)")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true", help="re-download instead of using data/maps/raw cache")
    args = ap.parse_args()
    raw = {k: fetch(k, args.refresh) for k in QUERIES}

    places = build_places(raw["places"])
    facilities = build_facilities(raw["facilities"], places)
    graph, road_feats = build_graph(raw["roads"], places)
    water_feats, water_geoms = water_features(raw["water"])
    hazards = build_hazards(water_geoms)

    write_json(MAPS / "places.json", {"attribution": ATTRIBUTION, "places": places}, pretty=True)
    write_json(MAPS / "facilities.json", {"attribution": ATTRIBUTION, "facilities": facilities}, pretty=True)
    write_json(MAPS / "road_graph.json", graph)
    write_json(
        MAPS / "basemap.json",
        {"type": "FeatureCollection", "properties": {"attribution": ATTRIBUTION}, "features": water_feats + road_feats},
    )
    write_json(DEMO / "hazard_zones.json", hazards, pretty=False)
    print(
        f"[geodata] graph: {len(graph['nodes'])} nodes, {len(graph['edges'])} edges; places {len(places)}; facilities {len(facilities)}"
    )


if __name__ == "__main__":
    main()
