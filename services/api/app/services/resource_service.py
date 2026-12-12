"""Resource allocation engine + mission (assignment) lifecycle.

Allocation is an explainable recommendation, never an automatic dispatch: for each
need derived from the incident, candidate units are ranked by road-network ETA
(hazard-aware A*, closures impassable), skill match, equipment match and route risk.
The operator accepts or rejects each recommendation.

Mission status transitions are forward-only (ASSIGNED < ACCEPTED < EN_ROUTE < ON_SCENE
< RESOLVED). A late update that would move a mission backwards (e.g. an EN_ROUTE
packet relayed hours later, after RESOLVED) is stored as history but not applied.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.timeutil import new_id, utcnow
from app.models import Incident, Resource, ResourceAssignment, Responder, ResponderStatus, User
from app.services.audit import audit
from app.services.geo import haversine_m
from app.services.incident_service import ASSIGNMENT_RANK, add_event, recompute_status, resolve_incident, touch
from app.services.ops_context import current_model, hazard_at
from app.services.routing_service import plan_route
from app.services.serializers import assignment_dict, resource_dict, responder_dict
from app.services.uow import queue_event

LAND_UNITS = {
    "AMBULANCE",
    "RESCUE_TEAM",
    "FIRE_VEHICLE",
    "WATER",
    "FOOD",
    "GENERATOR",
    "MEDICAL_KIT",
    "BLANKET",
    "VOLUNTEER",
    "OTHER",
}
BOAT_SPEED_KPH = 12.0
BOAT_DETOUR = 1.3
EVENT_FOR_STATUS = {
    "ACCEPTED": "RESPONDER_ACCEPTED",
    "EN_ROUTE": "RESPONDER_EN_ROUTE",
    "ON_SCENE": "RESPONDER_ON_SCENE",
    "RESOLVED": "RESOLVED",
    "DECLINED": "ASSIGNMENT_DECLINED",
    "CANCELLED": "ASSIGNMENT_DECLINED",
}
RESOURCE_STATUS_FOR = {"ASSIGNED": "ASSIGNED", "ACCEPTED": "ASSIGNED", "EN_ROUTE": "EN_ROUTE", "ON_SCENE": "ON_SCENE"}


def needs_for(db: Session, incident: Incident) -> list[dict[str, Any]]:
    hz = hazard_at(db, incident.lat, incident.lng)
    in_flood = bool(hz and hz.hazard_type == "FLOOD")
    t = incident.type
    needs: list[dict[str, Any]] = []

    def need(rtype: str, reason: str, skills: list[str] | None = None, equipment: list[str] | None = None) -> None:
        if not any(n["type"] == rtype for n in needs):
            needs.append(
                {"type": rtype, "reason": reason, "requiredSkills": skills or [], "preferredEquipment": equipment or []}
            )

    if t in ("PERSON_TRAPPED", "FLOOD") and in_flood:
        need("BOAT", "people in a flood zone need water rescue", ["FLOOD_CERTIFIED"], ["LIFE_JACKETS"])
        need("RESCUE_TEAM", "rescue / evacuation support", ["SWIFT_WATER"], ["ROPE", "LIFE_JACKETS"])
    elif t in ("PERSON_TRAPPED", "LANDSLIDE", "FLOOD"):
        need("RESCUE_TEAM", "search and rescue", [], ["ROPE"])
    if t == "BUILDING_COLLAPSE":
        need("RESCUE_TEAM", "collapse search and rescue", ["COLLAPSE_SAR"], ["HYDRAULIC_CUTTER"])
    if t == "FIRE":
        need("FIRE_VEHICLE", "active fire", ["FIREFIGHTING"], ["WATER_TANK"])
    if t == "MEDICAL_EMERGENCY" or incident.injured > 0 or incident.critical_medical:
        need(
            "AMBULANCE",
            "critical medical care"
            if incident.critical_medical
            else ("injured people" if incident.injured else "medical emergency"),
            ["ALS"] if incident.critical_medical else [],
            ["OXYGEN", "STRETCHER"],
        )
    if t == "WATER_SHORTAGE":
        need("WATER", "drinking water shortage")
    if t == "FOOD_SHORTAGE":
        need("FOOD", "food shortage")
    if t == "POWER_OUTAGE":
        need("GENERATOR", "critical power outage")
    return needs


def _score_candidate(
    res: Resource, incident: Incident, need: dict[str, Any], route: dict[str, Any] | None, straight_m: float
) -> dict[str, Any]:
    if res.type == "BOAT":
        dist_km = straight_m * BOAT_DETOUR / 1000
        eta = dist_km / BOAT_SPEED_KPH * 60
        travel: dict[str, Any] = {
            "mode": "water",
            "distanceKm": round(dist_km, 1),
            "etaMin": max(1, round(eta)),
            "note": "water route estimate (straight line x1.3 at 12 km/h)",
            "maxRisk": 0.0,
            "via": "across flood water",
        }
    elif route and route.get("found"):
        travel = {
            "mode": "road",
            "distanceKm": round(route["distanceM"] / 1000, 1),
            "etaMin": route["etaMin"],
            "note": route.get("viaSummary", ""),
            "maxRisk": route.get("maxRisk", 0.0),
            "via": route.get("viaSummary", ""),
            "avoided": route.get("avoided", []),
        }
    else:
        return {"eligible": False, "reason": "no passable road route"}
    req = need["requiredSkills"]
    have = set(res.skills or [])
    matched = [s for s in req if s in have]
    missing = [s for s in req if s not in have]
    skill = 1.0 if not req else len(matched) / len(req)
    pref = need["preferredEquipment"]
    equip_have = set(res.equipment or [])
    equip = 1.0 if not pref else len([e for e in pref if e in equip_have]) / len(pref)
    risk = float(travel["maxRisk"])
    score = 100 - travel["etaMin"] * 3 - (1 - skill) * 30 - (1 - equip) * 10 - risk * 10
    return {
        "eligible": True,
        "score": round(score, 1),
        "etaMin": travel["etaMin"],
        "distanceKm": travel["distanceKm"],
        "travelMode": travel["mode"],
        "travelNote": travel["note"],
        "routeRisk": "HIGH RISK" if risk >= 0.6 else ("CAUTION" if risk > 0 else "SAFE"),
        "avoidedRoads": [a["name"] for a in travel.get("avoided", []) if a.get("verdict") == "BLOCKED"],
        "skillsMatched": matched,
        "skillsMissing": missing,
        "equipmentMatched": [e for e in pref if e in equip_have],
        "factors": {
            "eta": travel["etaMin"],
            "skillMatch": skill,
            "equipmentMatch": round(equip, 2),
            "routeRisk": risk,
            "workload": 0,
        },
    }


def recommend(db: Session, incident: Incident, max_per_need: int = 3) -> dict[str, Any]:
    model, _ = current_model(db)
    needs = needs_for(db, incident)
    existing = {
        a.resource_id
        for a in db.scalars(select(ResourceAssignment).where(ResourceAssignment.incident_id == incident.id))
        if a.status not in ("DECLINED", "CANCELLED", "RESOLVED")
    }
    covered_types = {db.get(Resource, rid).type for rid in existing if db.get(Resource, rid)}  # type: ignore[union-attr]
    out = []
    for need in needs:
        if need["type"] in covered_types:
            out.append({**need, "status": "COVERED", "candidates": []})
            continue
        pool = [
            r
            for r in db.scalars(select(Resource).where(Resource.type == need["type"], Resource.status == "AVAILABLE"))
            if r.id not in existing
        ]
        pool.sort(key=lambda r: haversine_m(r.lat, r.lng, incident.lat, incident.lng))
        cands = []
        for r in pool[:6]:
            straight = haversine_m(r.lat, r.lng, incident.lat, incident.lng)
            route = (
                None
                if r.type == "BOAT"
                else plan_route(model.graph, model, r.lat, r.lng, incident.lat, incident.lng, "responder")
            )
            s = _score_candidate(r, incident, need, route, straight)
            if not s["eligible"]:
                continue
            reason = f"{s['distanceKm']} km, ETA {s['etaMin']} min"
            if s["skillsMatched"]:
                reason += f", {'/'.join(s['skillsMatched'])}"
            if s["skillsMissing"]:
                reason += f", lacks {'/'.join(s['skillsMissing'])}"
            if s["avoidedRoads"]:
                reason += f", avoids {', '.join(s['avoidedRoads'][:2])} (closed)"
            cands.append(
                {"resource": resource_dict(r), "straightLineKm": round(straight / 1000, 1), "reason": reason, **s}
            )
        cands.sort(key=lambda c: -c["score"])
        out.append({**need, "status": "RECOMMENDED" if cands else "UNAVAILABLE", "candidates": cands[:max_per_need]})
    return {
        "incidentId": incident.id,
        "needs": out,
        "engine": "allocation-v1",
        "explanation": "score = 100 - 3*ETA(min) - 30*(missing skills) - 10*(missing equipment) - 10*(route risk); ETA from hazard-aware road routing (boats: water estimate)",
    }


def create_assignment(
    db: Session,
    incident: Incident,
    resource: Resource,
    user: User | None,
    recommended: bool,
    candidate: dict[str, Any] | None,
    now: datetime | None = None,
    actor: str | None = None,
) -> ResourceAssignment:
    now = now or utcnow()
    if resource.status != "AVAILABLE":
        raise ValueError(f"{resource.name} is not available ({resource.status})")
    model, _ = current_model(db)
    route = None
    if resource.type != "BOAT":
        r = plan_route(model.graph, model, resource.lat, resource.lng, incident.lat, incident.lng, "responder")
        if r.get("found"):
            route = {
                k: r[k]
                for k in (
                    "distanceM",
                    "durationS",
                    "etaMin",
                    "geometry",
                    "roads",
                    "avoided",
                    "viaSummary",
                    "maxRisk",
                    "warnings",
                    "baseline",
                )
            }
    dist = (candidate or {}).get("distanceKm") or (
        round(route["distanceM"] / 1000, 1)
        if route
        else round(haversine_m(resource.lat, resource.lng, incident.lat, incident.lng) / 1000, 1)
    )
    eta = (candidate or {}).get("etaMin") or (route["etaMin"] if route else None)
    a = ResourceAssignment(
        id=new_id("ASG"),
        incident_id=incident.id,
        resource_id=resource.id,
        responder_id=resource.responder_id,
        status="ASSIGNED",
        recommended=recommended,
        score=(candidate or {}).get("score"),
        score_factors=(candidate or {}).get("factors") or {},
        distance_km=dist,
        eta_min=eta,
        route=route,
        assigned_by=user.name if user else actor,
        assigned_at=now,
        updated_at=now,
    )
    db.add(a)
    resource.status = "ASSIGNED"
    resource.current_assignment_id = a.id
    resource.updated_at = now
    resource.version += 1
    if resource.responder_id:
        rsp = db.get(Responder, resource.responder_id)
        if rsp:
            rsp.status = "BUSY"
            rsp.current_assignment_id = a.id
    incident.acknowledged_at = incident.acknowledged_at or now
    add_event(
        db,
        incident,
        "RESOURCE_ASSIGNED",
        {
            "assignmentId": a.id,
            "resourceId": resource.id,
            "resourceName": resource.name,
            "etaMin": eta,
            "distanceKm": dist,
            "recommended": recommended,
        },
        user=user,
        actor=actor,
        occurred_at=now,
    )
    if user:
        audit(
            db,
            user,
            "resource.assigned",
            "incident",
            incident.id,
            {"resource": resource.name, "assignmentId": a.id, "recommended": recommended},
        )
    db.flush()
    recompute_status(db, incident)
    touch(db, incident)
    data = assignment_dict(a, resource)
    queue_event(db, "RESOURCE_ASSIGNED", data, ("command",))
    queue_event(db, "RESOURCE_ASSIGNED", data, ("responders",), responder_id=resource.responder_id)
    queue_event(db, "RESOURCE_STATUS_UPDATED", resource_dict(resource), ("command",))
    return a


def release_assignment(db: Session, a: ResourceAssignment, status: str, now: datetime) -> None:
    a.status = status
    a.ended_at = now
    if status == "RESOLVED":
        a.resolved_at = a.resolved_at or now
    a.updated_at = now
    a.version += 1
    res = db.get(Resource, a.resource_id)
    if res and res.current_assignment_id == a.id:
        res.status = "AVAILABLE"
        res.current_assignment_id = None
        res.updated_at = now
        res.version += 1
        queue_event(db, "RESOURCE_STATUS_UPDATED", resource_dict(res), ("command",))
    if a.responder_id:
        rsp = db.get(Responder, a.responder_id)
        if rsp and rsp.current_assignment_id == a.id:
            rsp.current_assignment_id = None
            rsp.status = "AVAILABLE"
            queue_event(db, "RESPONDER_STATUS_UPDATED", responder_dict(rsp), ("command",))


def update_assignment_status(
    db: Session,
    a: ResourceAssignment,
    new_status: str,
    actor: str,
    user: User | None = None,
    reported_at: datetime | None = None,
    packet_id: str | None = None,
    lat: float | None = None,
    lng: float | None = None,
    note: str | None = None,
) -> dict[str, Any]:
    now = utcnow()
    # Server timestamp authority: client clocks can be wrong; never accept future times.
    at = min(reported_at or now, now)
    incident = db.get(Incident, a.incident_id)
    assert incident is not None
    history = ResponderStatus(
        id=packet_id or new_id("RST"),
        responder_id=a.responder_id or "UNLINKED",
        status=new_status,
        assignment_id=a.id,
        incident_id=a.incident_id,
        lat=lat,
        lng=lng,
        note=note,
        reported_at=at,
        received_at=now,
        packet_id=packet_id,
    )
    current_rank = ASSIGNMENT_RANK[a.status]
    new_rank = ASSIGNMENT_RANK.get(new_status)
    if new_rank is None:
        raise ValueError(f"invalid status {new_status}")
    applied = True
    reason = None
    if a.status in ("RESOLVED", "DECLINED", "CANCELLED"):
        applied, reason = False, f"mission already {a.status}"
    elif new_status in ("DECLINED", "CANCELLED"):
        if new_status == "DECLINED" and a.status not in ("ASSIGNED", "ACCEPTED"):
            applied, reason = False, "cannot decline after departing"
    elif new_rank <= current_rank:
        applied, reason = False, f"stale transition {a.status} -> {new_status}"
    history.applied = applied
    history.reason = reason
    if a.responder_id and db.get(Responder, a.responder_id):
        db.add(history)
    if not applied:
        add_event(
            db,
            incident,
            "STALE_UPDATE_IGNORED",
            {"assignmentId": a.id, "requested": new_status, "current": a.status, "reason": reason},
            actor=actor,
            occurred_at=at,
            packet_id=packet_id,
            applied=False,
        )
        return {"applied": False, "reason": reason, "assignment": assignment_dict(a, db.get(Resource, a.resource_id))}

    res = db.get(Resource, a.resource_id)
    if lat is not None and lng is not None and res:
        res.lat, res.lng = lat, lng
    if new_status in ("DECLINED", "CANCELLED"):
        release_assignment(db, a, new_status, at)
    elif new_status == "RESOLVED":
        a.resolved_at = at
        if res:
            res.lat, res.lng = incident.lat, incident.lng
        release_assignment(db, a, "RESOLVED", at)
    else:
        a.status = new_status
        setattr(a, {"ACCEPTED": "accepted_at", "EN_ROUTE": "en_route_at", "ON_SCENE": "on_scene_at"}[new_status], at)
        if new_status == "ACCEPTED" and a.accepted_at is None:
            a.accepted_at = at
        a.updated_at = now
        a.version += 1
        if res:
            res.status = RESOURCE_STATUS_FOR[new_status]
            if new_status == "ON_SCENE":
                res.lat, res.lng = incident.lat, incident.lng
            res.updated_at = now
            res.version += 1
    if a.responder_id:
        rsp = db.get(Responder, a.responder_id)
        if rsp:
            rsp.last_seen_at = now
            if res:
                rsp.lat, rsp.lng = res.lat, res.lng
            queue_event(
                db, "RESPONDER_STATUS_UPDATED", {**responder_dict(rsp), "missionStatus": new_status}, ("command",)
            )
    add_event(
        db,
        incident,
        EVENT_FOR_STATUS[new_status],
        {"assignmentId": a.id, "resource": res.name if res else a.resource_id, "note": note},
        user=user,
        actor=actor,
        occurred_at=at,
        packet_id=packet_id,
    )
    if user:
        audit(db, user, "assignment.status", "assignment", a.id, {"status": new_status, "incidentId": incident.id})
    if new_status == "RESOLVED" and incident.status != "RESOLVED":
        resolve_incident(db, incident, None, note or f"resolved by {actor}", actor=actor)
    else:
        recompute_status(db, incident)
        touch(db, incident)
    if res:
        queue_event(db, "RESOURCE_STATUS_UPDATED", resource_dict(res), ("command",))
    data = assignment_dict(a, res)
    queue_event(db, "RESOURCE_ASSIGNED" if new_status == "ASSIGNED" else "RESPONDER_STATUS_UPDATED", data, ("command",))
    queue_event(db, "RESPONDER_STATUS_UPDATED", data, ("responders",), responder_id=a.responder_id)
    return {"applied": True, "reason": None, "assignment": data}


def missions_for(db: Session, responder_id: str) -> list[ResourceAssignment]:
    rows = list(db.scalars(select(ResourceAssignment).where(ResourceAssignment.responder_id == responder_id)))
    order = {"ON_SCENE": 0, "EN_ROUTE": 1, "ACCEPTED": 2, "ASSIGNED": 3, "RESOLVED": 5, "DECLINED": 6, "CANCELLED": 6}
    return sorted(rows, key=lambda a: (order.get(a.status, 9), -a.assigned_at.timestamp()))
