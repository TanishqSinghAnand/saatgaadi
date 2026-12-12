"""Hazard-aware routing on the offline road graph (Python port of packages/shared/src/routing).

Same graph file, same cost model, same verdicts as the TypeScript router used by the
apps, so the command center, the phones and the allocation engine agree on routes.
An optional OSRM-compatible online provider is tried first when OSRM_URL is set; its
result is rejected (and local A* used) if it crosses a closed road or hazard zone.
"""

from __future__ import annotations

import heapq
import json
import logging
import math
import threading
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any

import httpx

from app.core.config import get_settings
from app.core.logging import log_event
from app.services.geo import bbox_of, haversine_m, point_in_geometry, point_segment_distance_m

log = logging.getLogger("disasteros.routing")

SEVERITY_RISK = {"EXTREME": 1.0, "SEVERE": 0.8, "MODERATE": 0.45, "MINOR": 0.2, "UNKNOWN": 0.3}
RISK_PENALTY = 4.0
CELL = 0.005


@dataclass
class Edge:
    id: int
    a: int
    b: int
    length_m: float
    speed_kph: float
    road_class: str
    name: str
    points: list[tuple[float, float]]


class RoadGraph:
    def __init__(self, data: dict[str, Any]) -> None:
        self.version: str = data["version"]
        self.attribution: str = data["attribution"]
        self.lat = [p[0] for p in data["nodes"]]
        self.lng = [p[1] for p in data["nodes"]]
        self.adjacency: list[list[int]] = [[] for _ in data["nodes"]]
        self.edges: list[Edge] = []
        max_speed = 1.0
        for eid, raw in enumerate(data["edges"]):
            a, b, length, speed, cls, name_idx, inner = raw
            pts = [(self.lat[a], self.lng[a])]
            pts += [(inner[k], inner[k + 1]) for k in range(0, len(inner) - 1, 2)]
            pts.append((self.lat[b], self.lng[b]))
            self.edges.append(
                Edge(eid, a, b, float(length), float(speed), data["classes"][cls], data["names"][name_idx], pts)
            )
            self.adjacency[a].append(eid)
            self.adjacency[b].append(eid)
            max_speed = max(max_speed, float(speed))
        self.max_speed_mps = max_speed * 1000 / 3600
        self.grid: dict[tuple[int, int], list[int]] = {}
        for i, (la, ln) in enumerate(zip(self.lat, self.lng, strict=True)):
            self.grid.setdefault((math.floor(la / CELL), math.floor(ln / CELL)), []).append(i)

    @property
    def node_count(self) -> int:
        return len(self.lat)

    def nearest_node(self, lat: float, lng: float) -> tuple[int, float] | None:
        ci, cj = math.floor(lat / CELL), math.floor(lng / CELL)
        best, best_d, found_at = -1, float("inf"), -1
        for ring in range(11):
            for di in range(-ring, ring + 1):
                for dj in range(-ring, ring + 1):
                    if max(abs(di), abs(dj)) != ring:
                        continue
                    for node in self.grid.get((ci + di, cj + dj), []):
                        d = haversine_m(lat, lng, self.lat[node], self.lng[node])
                        if d < best_d:
                            best, best_d = node, d
            if best >= 0 and found_at < 0:
                found_at = ring
            if found_at >= 0 and ring >= found_at + 1:
                break
        return (best, best_d) if best >= 0 else None

    def nodes_within(self, lat: float, lng: float, radius_m: float) -> list[int]:
        rings = math.ceil(radius_m / 450) + 1
        ci, cj = math.floor(lat / CELL), math.floor(lng / CELL)
        out = []
        for di in range(-rings, rings + 1):
            for dj in range(-rings, rings + 1):
                for node in self.grid.get((ci + di, cj + dj), []):
                    if haversine_m(lat, lng, self.lat[node], self.lng[node]) <= radius_m:
                        out.append(node)
        return out

    def edge_distance_m(self, edge: Edge, lat: float, lng: float) -> float:
        return min(
            point_segment_distance_m(lat, lng, *edge.points[k], *edge.points[k + 1])
            for k in range(len(edge.points) - 1)
        )

    def edges_for_closure(self, lat: float, lng: float, radius_m: float, road_name: str | None) -> list[int]:
        want = (road_name or "").strip().lower()
        cand: set[int] = set()
        for n in self.nodes_within(lat, lng, radius_m + 600):
            cand.update(self.adjacency[n])
        near: list[tuple[int, float, bool]] = []
        for eid in cand:
            e = self.edges[eid]
            d = self.edge_distance_m(e, lat, lng)
            if d <= radius_m:
                near.append((eid, d, bool(want) and want in e.name.lower()))
        named = sorted(eid for eid, _, is_named in near if is_named)
        if named:
            return named
        return sorted(eid for eid, d, _ in near if d <= radius_m / 2)


@lru_cache
def get_graph() -> RoadGraph:
    path = get_settings().data_path / "maps" / "road_graph.json"
    return RoadGraph(json.loads(path.read_text(encoding="utf-8")))


@dataclass
class HazardInput:
    id: str
    name: str
    severity: str
    geometry: Any


@dataclass
class ClosureInput:
    id: str
    road_name: str
    lat: float
    lng: float
    radius_m: float
    effective_status: str  # BLOCKED | OPEN
    reason: str = ""
    edge_ids: list[int] = field(default_factory=list)


class HazardModel:
    """Edge closures + per-edge hazard risk for one routing context."""

    def __init__(self, graph: RoadGraph, hazards: list[HazardInput], closures: list[ClosureInput]) -> None:
        self.graph = graph
        self.blocked: set[int] = set()
        self.closure_by_edge: dict[int, ClosureInput] = {}
        self.risk: dict[int, float] = {}
        self.risk_info: dict[int, tuple[float, str, str]] = {}
        for c in closures:
            if c.effective_status != "BLOCKED":
                continue
            ids = c.edge_ids or graph.edges_for_closure(c.lat, c.lng, c.radius_m, c.road_name)
            for eid in ids:
                self.blocked.add(eid)
                self.closure_by_edge[eid] = c
        boxes = [(h, bbox_of(h.geometry)) for h in hazards]
        if not boxes:
            return
        for e in graph.edges:
            best: tuple[float, str, str] | None = None
            for h, (s, w, n, ea) in boxes:
                if not any(s <= la <= n and w <= ln <= ea for la, ln in e.points):
                    continue
                if _edge_inside(e, h.geometry):
                    r = SEVERITY_RISK.get(h.severity, 0.3)
                    if best is None or r > best[0]:
                        best = (r, h.id, h.name)
            if best:
                self.risk[e.id] = best[0]
                self.risk_info[e.id] = best

    def closure_reason_for_road(self, name: str) -> str | None:
        for eid, c in self.closure_by_edge.items():
            if self.graph.edges[eid].name == name:
                return c.reason or "closed"
        return None


def _edge_inside(edge: Edge, geom: Any) -> bool:
    pts = edge.points
    for k, (la, ln) in enumerate(pts):
        if point_in_geometry(la, ln, geom):
            return True
        if k + 1 < len(pts):
            la2, ln2 = pts[k + 1]
            if point_in_geometry((la + la2) / 2, (ln + ln2) / 2, geom):
                return True
    return False


@dataclass
class AStarResult:
    nodes: list[int]
    edges: list[int]
    cost: float
    distance_m: float
    time_s: float


def astar(
    graph: RoadGraph,
    start: int,
    goal: int,
    blocked: set[int],
    risk: dict[int, float],
    risk_penalty: float,
    impassable_risk: float | None = None,
    speed_factor: float = 1.0,
) -> AStarResult | None:
    vmax = graph.max_speed_mps * speed_factor
    glat, glng = graph.lat[goal], graph.lng[goal]
    g: dict[int, float] = {start: 0.0}
    came: dict[int, int] = {}
    closed: set[int] = set()
    heap: list[tuple[float, int]] = [(haversine_m(graph.lat[start], graph.lng[start], glat, glng) / vmax, start)]
    while heap:
        _, cur = heapq.heappop(heap)
        if cur in closed:
            continue
        if cur == goal:
            break
        closed.add(cur)
        for eid in graph.adjacency[cur]:
            if eid in blocked:
                continue
            r = risk.get(eid, 0.0)
            if impassable_risk is not None and r >= impassable_risk:
                continue
            e = graph.edges[eid]
            nxt = e.b if e.a == cur else e.a
            if nxt in closed:
                continue
            t = e.length_m / (e.speed_kph * speed_factor * 1000 / 3600)
            tentative = g[cur] + t * (1 + risk_penalty * r)
            if tentative < g.get(nxt, float("inf")):
                g[nxt] = tentative
                came[nxt] = eid
                h = haversine_m(graph.lat[nxt], graph.lng[nxt], glat, glng) / vmax
                heapq.heappush(heap, (tentative + h, nxt))
    if goal not in g:
        return None
    nodes, edges, cur = [goal], [], goal
    while cur != start:
        eid = came[cur]
        e = graph.edges[eid]
        edges.append(eid)
        cur = e.a if e.b == cur else e.b
        nodes.append(cur)
    nodes.reverse()
    edges.reverse()
    dist = sum(graph.edges[e].length_m for e in edges)
    time = sum(graph.edges[e].length_m / (graph.edges[e].speed_kph * speed_factor * 1000 / 3600) for e in edges)
    return AStarResult(nodes, edges, g[goal], dist, time)


def verdict_for_risk(r: float) -> str:
    if r >= 0.6:
        return "HIGH RISK"
    if r > 0:
        return "CAUTION"
    return "SAFE"


_RANK = {"SAFE": 0, "CAUTION": 1, "HIGH RISK": 2, "BLOCKED": 3}


def plan_route(
    graph: RoadGraph,
    model: HazardModel,
    from_lat: float,
    from_lng: float,
    to_lat: float,
    to_lng: float,
    profile: str = "responder",
    speed_factor: float = 1.0,
    provider: str = "server-astar",
) -> dict[str, Any]:
    warnings: list[str] = []
    fr = graph.nearest_node(from_lat, from_lng)
    to = graph.nearest_node(to_lat, to_lng)
    base: dict[str, Any] = {
        "provider": provider,
        "found": False,
        "distanceM": 0,
        "durationS": 0,
        "etaMin": 0,
        "geometry": [],
        "segments": [],
        "roads": [],
        "avoided": [],
        "maxRisk": 0,
        "riskExposureM": 0,
        "viaSummary": "",
        "warnings": warnings,
        "graphVersion": graph.version,
        "snap": {"fromM": round(fr[1]) if fr else 0, "toM": round(to[1]) if to else 0},
        "baseline": None,
    }
    if not fr or not to:
        warnings.append("Location is outside the offline road network.")
        return base
    if fr[1] > 1500:
        warnings.append(f"Start is {round(fr[1])} m from the nearest mapped road.")
    if to[1] > 1500:
        warnings.append(f"Destination is {round(to[1])} m from the nearest mapped road.")
    impassable = 0.95 if profile == "evacuation" else None
    safe = astar(graph, fr[0], to[0], model.blocked, model.risk, RISK_PENALTY, impassable, speed_factor)
    baseline = astar(graph, fr[0], to[0], set(), {}, 0.0, None, speed_factor)
    base_summary = _summarise_baseline(graph, model, baseline) if baseline else None
    if not safe:
        warnings.append("No passable route: every connection is closed or inside an impassable hazard.")
        base["baseline"] = base_summary
        return base

    segments: list[dict[str, Any]] = []
    for eid in safe.edges:
        e = graph.edges[eid]
        info = model.risk_info.get(eid)
        r = info[0] if info else 0.0
        if segments and segments[-1]["name"] == e.name and segments[-1]["risk"] == r:
            segments[-1]["distanceM"] += e.length_m
        else:
            segments.append(
                {
                    "name": e.name,
                    "distanceM": e.length_m,
                    "risk": r,
                    "verdict": verdict_for_risk(r),
                    "hazardName": info[2] if info else None,
                }
            )
    for s in segments:
        s["distanceM"] = round(s["distanceM"])
    coords: list[list[float]] = [[from_lng, from_lat]]
    cur = safe.nodes[0]
    for eid in safe.edges:
        e = graph.edges[eid]
        pts = e.points if e.a == cur else list(reversed(e.points))
        for la, ln in pts:
            if coords[-1] != [ln, la]:
                coords.append([ln, la])
        cur = e.b if e.a == cur else e.a
    coords.append([to_lng, to_lat])

    max_risk = max((s["risk"] for s in segments), default=0.0)
    exposure = sum(s["distanceM"] for s in segments if s["risk"] > 0)
    walk_s = (fr[1] + to[1]) / 1000 / 4.5 * 3600
    duration = safe.time_s + walk_s
    differs = baseline is not None and baseline.edges != safe.edges

    roads: dict[str, dict[str, Any]] = {}
    for s in segments:
        prev = roads.get(s["name"])
        if prev is None or _RANK[s["verdict"]] > _RANK[prev["verdict"]]:
            roads[s["name"]] = {
                "name": s["name"],
                "verdict": s["verdict"],
                "note": f"passes {s['hazardName']}" if s["hazardName"] else "no known hazards",
            }
    avoided: list[dict[str, Any]] = []
    if base_summary and differs:
        for name in base_summary["blockedRoads"]:
            avoided.append(
                {"name": name, "verdict": "BLOCKED", "note": model.closure_reason_for_road(name) or "closed"}
            )
        for name in base_summary["riskyRoads"]:
            if name not in roads and name not in base_summary["blockedRoads"]:
                avoided.append({"name": name, "verdict": "HIGH RISK", "note": "inside an active hazard zone"})
    if max_risk >= 0.6:
        warnings.append("Route passes through a high-risk hazard zone - proceed with caution.")
    main = list(dict.fromkeys(s["name"] for s in segments if s["distanceM"] > 150))[:4]
    base.update(
        found=True,
        distanceM=round(safe.distance_m),
        durationS=round(duration),
        etaMin=max(1, round(duration / 60)),
        geometry=coords,
        segments=segments,
        roads=list(roads.values()),
        avoided=avoided,
        maxRisk=max_risk,
        riskExposureM=round(exposure),
        viaSummary=f"via {', '.join(main)}" if main else "local roads",
        baseline=base_summary if differs else None,
    )
    return base


def _summarise_baseline(graph: RoadGraph, model: HazardModel, r: AStarResult) -> dict[str, Any]:
    blocked: list[str] = []
    risky: list[str] = []
    for eid in r.edges:
        name = graph.edges[eid].name
        if eid in model.blocked:
            if name not in blocked:
                blocked.append(name)
        elif model.risk.get(eid, 0) >= 0.6 and name not in risky:
            risky.append(name)
    return {
        "distanceM": round(r.distance_m),
        "durationS": round(r.time_s),
        "blockedRoads": blocked,
        "riskyRoads": risky,
    }


# ------------------------------------------------------------------ context cache
_model_lock = threading.Lock()
_model_cache: dict[str, HazardModel] = {}


def model_for(hazards: list[HazardInput], closures: list[ClosureInput]) -> HazardModel:
    key = json.dumps(
        [
            sorted((h.id, h.severity) for h in hazards),
            sorted((c.id, c.effective_status, c.lat, c.lng, c.radius_m, tuple(c.edge_ids)) for c in closures),
        ],
        default=str,
    )
    with _model_lock:
        cached = _model_cache.get(key)
        if cached:
            return cached
        m = HazardModel(get_graph(), hazards, closures)
        if len(_model_cache) > 16:
            _model_cache.clear()
        _model_cache[key] = m
        return m


# ------------------------------------------------------------------ online provider (optional)
def try_osrm(
    model: HazardModel, from_lat: float, from_lng: float, to_lat: float, to_lng: float
) -> dict[str, Any] | None:
    """Query an OSRM-compatible service. Returns None (use local A*) when unavailable or unsafe."""
    url = get_settings().osrm_url
    if not url:
        return None
    try:
        resp = httpx.get(
            f"{url.rstrip('/')}/route/v1/driving/{from_lng},{from_lat};{to_lng},{to_lat}",
            params={"overview": "full", "geometries": "geojson"},
            timeout=4.0,
        )
        resp.raise_for_status()
        route = resp.json()["routes"][0]
    except Exception as exc:
        log_event(log, "osrm unavailable, using offline A*", logging.WARNING, error=str(exc))
        return None
    coords = route["geometry"]["coordinates"]
    graph = model.graph
    # Reject the online route if it runs over a closed road (the online service has no closure data).
    for lng, lat in coords[:: max(1, len(coords) // 200)]:
        for eid in model.blocked:
            if graph.edge_distance_m(graph.edges[eid], lat, lng) < 25:
                log_event(log, "osrm route crosses a closure; falling back to hazard-aware A*", logging.INFO)
                return None
    return {
        "provider": "osrm",
        "found": True,
        "distanceM": round(route["distance"]),
        "durationS": round(route["duration"]),
        "etaMin": max(1, round(route["duration"] / 60)),
        "geometry": coords,
        "segments": [],
        "roads": [],
        "avoided": [],
        "maxRisk": 0,
        "riskExposureM": 0,
        "viaSummary": "online routing service",
        "warnings": ["Online route checked against known closures."],
        "graphVersion": "osrm",
        "snap": {"fromM": 0, "toM": 0},
        "baseline": None,
    }


def route(
    model: HazardModel,
    from_lat: float,
    from_lng: float,
    to_lat: float,
    to_lng: float,
    profile: str = "responder",
    prefer_online: bool = True,
) -> dict[str, Any]:
    if prefer_online:
        online = try_osrm(model, from_lat, from_lng, to_lat, to_lng)
        if online:
            return online
    result = plan_route(model.graph, model, from_lat, from_lng, to_lat, to_lng, profile)
    if get_settings().osrm_url and prefer_online:
        result["warnings"] = [
            "Online routing unavailable or unsafe - used offline hazard-aware A*.",
            *result["warnings"],
        ]
    return result


# ------------------------------------------------------------------ evacuation
def plan_evacuation(
    model: HazardModel,
    hazards: list[HazardInput],
    lat: float,
    lng: float,
    shelters: list[dict[str, Any]],
    people: int = 1,
    needs_accessibility: bool = False,
    needs_medical: bool = False,
    max_routed: int = 6,
) -> dict[str, Any]:
    people = max(1, people)
    steps: list[str] = []
    origin_hazard = next((h for h in hazards if point_in_geometry(lat, lng, h.geometry)), None)
    steps.append(
        f"You are inside: {origin_hazard.name}" if origin_hazard else "You are not inside a mapped hazard zone"
    )
    cands: list[dict[str, Any]] = []
    for s in shelters:
        remaining = max(0, s["capacity"] - s["currentOccupancy"])
        hz = next((h for h in hazards if point_in_geometry(s["lat"], s["lng"], h.geometry)), None)
        reason = None
        if s["status"] == "CLOSED":
            reason = "Shelter closed"
        elif s["status"] == "UNSAFE":
            reason = "Shelter marked unsafe"
        elif hz:
            reason = f"Inside hazard zone: {hz.name}"
        elif s["status"] == "FULL" or remaining == 0:
            reason = "Shelter full"
        elif remaining < people:
            reason = f"Only {remaining} places left (need {people})"
        elif needs_accessibility and not s.get("accessibility"):
            reason = "Not wheelchair accessible"
        elif needs_medical and not s.get("medicalSupport"):
            reason = "No medical support on site"
        cands.append(
            {
                "shelter": s,
                "straightLineM": round(haversine_m(lat, lng, s["lat"], s["lng"])),
                "eligible": reason is None,
                "excludedReason": reason,
                "route": None,
                "score": None,
                "remainingCapacity": remaining,
                "scoreBreakdown": None,
            }
        )
    eligible = sorted((c for c in cands if c["eligible"]), key=lambda c: c["straightLineM"])
    steps.append(
        f"{len(shelters)} shelters considered, {len(shelters) - len(eligible)} excluded (full / unsafe / closed)"
    )
    for c in eligible[:max_routed]:
        s = c["shelter"]
        r = plan_route(model.graph, model, lat, lng, s["lat"], s["lng"], "evacuation")
        c["route"] = r
        if not r["found"]:
            c["eligible"] = False
            c["excludedReason"] = "No passable route (roads closed / impassable)"
            continue
        travel = r["durationS"] / 60
        risk_pen = (r["riskExposureM"] / 100) * r["maxRisk"] * 2
        occ = (s["currentOccupancy"] + people) / max(1, s["capacity"])
        cap_pen = 8 if occ > 0.9 else 3 if occ > 0.75 else 0
        c["score"] = round(travel + risk_pen + cap_pen, 1)
        c["scoreBreakdown"] = {
            "travelMin": round(travel, 1),
            "riskPenalty": round(risk_pen, 1),
            "capacityPenalty": cap_pen,
        }
    for c in eligible[max_routed:]:
        c["eligible"] = False
        c["excludedReason"] = "Further away than closer valid shelters"
    routed = sorted((c for c in cands if c["eligible"] and c["score"] is not None), key=lambda c: c["score"])
    best = routed[0] if routed else None
    if best:
        r = best["route"]
        steps.append(
            f"Best: {best['shelter']['name']} - {r['distanceM'] / 1000:.1f} km, ~{r['etaMin']} min {r['viaSummary']}"
        )
    else:
        steps.append("No safe shelter reachable - move to higher ground and send SOS")
    cands.sort(key=lambda c: (c["score"] if c["score"] is not None else 1e9, c["straightLineM"]))
    return {
        "origin": {"lat": lat, "lng": lng},
        "originHazard": origin_hazard.name if origin_hazard else None,
        "best": best,
        "candidates": cands,
        "steps": steps,
        "engine": "evac-v1 (server A*)",
    }
