"""Live metrics and response-gap analysis - every number is computed from current data."""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.timeutil import iso, utcnow
from app.models import (
    Alert,
    Device,
    Incident,
    IncidentCluster,
    Message,
    NetworkStateLog,
    Resource,
    ResourceAssignment,
    Responder,
    Shelter,
    SimulationState,
)
from app.services.geo import haversine_m, places
from app.services.simulation_service import get_network, mesh_stats
from app.services.verification_service import is_stale

OPEN = ("NEW", "TRIAGED", "ASSIGNED", "EN_ROUTE", "ON_SCENE")
ACTIVE_ASSIGNMENT = ("ASSIGNED", "ACCEPTED", "EN_ROUTE", "ON_SCENE")
FIELD_UNITS = ("AMBULANCE", "RESCUE_TEAM", "BOAT", "FIRE_VEHICLE")


def offline_seconds(db: Session) -> int:
    st = db.get(SimulationState, 1)
    since = st.reset_at if st else None
    q = select(NetworkStateLog).order_by(NetworkStateLog.at)
    if since is not None:
        q = q.where(NetworkStateLog.at >= since)
    rows = list(db.scalars(q))
    total = 0.0
    now = utcnow()
    for i, r in enumerate(rows):
        end = rows[i + 1].at if i + 1 < len(rows) else now
        if r.state != "ONLINE":
            total += (end - r.at).total_seconds()
    return int(total)


def compute(db: Session) -> dict[str, Any]:
    now = utcnow()
    incidents = list(db.scalars(select(Incident)))
    open_inc = [i for i in incidents if i.status in OPEN]
    assignments = list(db.scalars(select(ResourceAssignment)))
    resources = list(db.scalars(select(Resource)))
    shelters = list(db.scalars(select(Shelter)))
    msgs_total = db.scalar(select(func.count()).select_from(Message)) or 0
    relayed = list(db.scalars(select(Message.hop_count).where(Message.hop_count > 0)))
    dup_packets = db.scalar(select(func.coalesce(func.sum(Message.duplicate_count), 0))) or 0
    merged_reports = (
        db.scalar(select(func.count()).select_from(IncidentCluster).where(IncidentCluster.decision == "MERGED")) or 0
    )
    device_queued = sum(
        int((d.last_stats or {}).get("queued", 0))
        for d in db.scalars(select(Device).where(Device.is_simulated.is_(False)))
    )
    sim = mesh_stats(db)

    first_assign: dict[str, Any] = {}
    for a in assignments:
        if a.incident_id not in first_assign or a.assigned_at < first_assign[a.incident_id]:
            first_assign[a.incident_id] = a.assigned_at
    by_id = {i.id: i for i in incidents}
    assign_minutes = [
        (t - by_id[iid].created_at).total_seconds() / 60
        for iid, t in first_assign.items()
        if iid in by_id and t >= by_id[iid].created_at
    ]
    scene_minutes = [(a.on_scene_at - a.assigned_at).total_seconds() / 60 for a in assignments if a.on_scene_at]
    cap = sum(s.capacity for s in shelters)
    occ = sum(s.current_occupancy for s in shelters)

    pr = Counter(i.priority for i in open_inc)
    ver = Counter(i.verification_status for i in open_inc)
    return {
        "generatedAt": iso(now),
        "incidents": {
            "total": len(incidents),
            "open": len(open_inc),
            "p1": pr.get("P1", 0),
            "p2": pr.get("P2", 0),
            "p3": pr.get("P3", 0),
            "verified": ver.get("RESPONDER_VERIFIED", 0) + ver.get("OFFICIAL", 0),
            "corroborated": ver.get("CORROBORATED", 0),
            "unverified": ver.get("UNVERIFIED", 0),
            "disputed": ver.get("DISPUTED", 0),
            "stale": sum(1 for i in open_inc if is_stale(i)),
            "resolved": sum(1 for i in incidents if i.status == "RESOLVED"),
            "unassignedP1": sum(1 for i in open_inc if i.priority == "P1" and i.status in ("NEW", "TRIAGED")),
            "sos": sum(1 for i in incidents if i.is_sos),
        },
        "messages": {
            "received": msgs_total,
            "relayed": len(relayed),
            "averageRelayHops": round(sum(relayed) / len(relayed), 2) if relayed else 0,
            "duplicatePacketsDropped": int(dup_packets),
            "reportsMerged": merged_reports,
            "queuedInField": sim["simQueued"] + device_queued,
            "queuedOnRealDevices": device_queued,
            "queuedOnSimulatedPhones": sim["simQueued"],
            "created": msgs_total + sim["simQueued"] + device_queued,
            "simulatedHops": sim["simHopEvents"],
        },
        "resources": {
            "total": len(resources),
            "available": sum(1 for r in resources if r.status == "AVAILABLE"),
            "deployed": sum(1 for r in resources if r.status in ("ASSIGNED", "EN_ROUTE", "ON_SCENE")),
            "unavailable": sum(1 for r in resources if r.status == "UNAVAILABLE"),
            "ambulancesAvailable": sum(1 for r in resources if r.type == "AMBULANCE" and r.status == "AVAILABLE"),
            "respondersAvailable": sum(1 for r in db.scalars(select(Responder)) if r.status == "AVAILABLE"),
        },
        "response": {
            "dispatched": len(assignments),
            "active": sum(1 for a in assignments if a.status in ACTIVE_ASSIGNMENT),
            "completed": sum(1 for a in assignments if a.status == "RESOLVED"),
            "averageAssignmentMin": round(sum(assign_minutes) / len(assign_minutes), 1) if assign_minutes else None,
            "averageToSceneMin": round(sum(scene_minutes) / len(scene_minutes), 1) if scene_minutes else None,
        },
        "shelters": {
            "open": sum(1 for s in shelters if s.status == "OPEN"),
            "full": sum(1 for s in shelters if s.status == "FULL"),
            "capacity": cap,
            "occupancy": occ,
            "occupancyPct": round(occ * 100 / cap) if cap else 0,
            "nearCapacity": [s.name for s in shelters if s.capacity and s.current_occupancy / s.capacity >= 0.85],
        },
        "alerts": {
            "active": db.scalar(select(func.count()).select_from(Alert).where(Alert.status.in_(("ACTIVE", "UPDATED"))))
            or 0
        },
        "network": {**get_network(db), "offlineSeconds": offline_seconds(db)},
    }


def charts(db: Session, hours: int = 6, bucket_min: int = 30) -> dict[str, Any]:
    now = utcnow()
    start = now - timedelta(hours=hours)
    incidents = list(db.scalars(select(Incident)))
    buckets: dict[int, int] = defaultdict(int)
    for i in incidents:
        if i.created_at >= start:
            buckets[int((i.created_at - start).total_seconds() // (bucket_min * 60))] += 1
    n = hours * 60 // bucket_min
    series = [{"t": iso(start + timedelta(minutes=bucket_min * k)), "count": buckets.get(k, 0)} for k in range(n + 1)]
    open_inc = [i for i in incidents if i.status in OPEN]
    return {
        "incidentsOverTime": series,
        "priority": [{"key": p, "count": sum(1 for i in open_inc if i.priority == p)} for p in ("P1", "P2", "P3")],
        "categories": sorted(
            ({"key": k, "count": v} for k, v in Counter(i.type for i in open_inc).items()), key=lambda d: -d["count"]
        ),
        "status": [
            {"key": s, "count": sum(1 for i in incidents if i.status == s)}
            for s in ("NEW", "TRIAGED", "ASSIGNED", "EN_ROUTE", "ON_SCENE", "RESOLVED")
        ],
        "shelters": [
            {"key": s.name, "id": s.id, "occupancy": s.current_occupancy, "capacity": s.capacity}
            for s in db.scalars(select(Shelter).order_by(Shelter.name))
        ],
        "bucketMinutes": bucket_min,
    }


def response_gaps(db: Session) -> list[dict[str, Any]]:
    open_inc = [i for i in db.scalars(select(Incident).where(Incident.status.in_(OPEN)))]
    by_area: dict[str, list[Incident]] = defaultdict(list)
    for i in open_inc:
        by_area[i.area or "Unknown"].append(i)
    active = [a for a in db.scalars(select(ResourceAssignment).where(ResourceAssignment.status.in_(ACTIVE_ASSIGNMENT)))]
    assigned_by_incident = Counter(a.incident_id for a in active)
    available = [
        r for r in db.scalars(select(Resource).where(Resource.status == "AVAILABLE", Resource.type.in_(FIELD_UNITS)))
    ]
    shelters = [s for s in db.scalars(select(Shelter).where(Shelter.status == "OPEN"))]
    place_index = {p["name"]: p for p in places()}
    out = []
    for area, incs in by_area.items():
        name = area.split(",")[0]
        p = place_index.get(name)
        lat = p["lat"] if p else sum(i.lat for i in incs) / len(incs)
        lng = p["lng"] if p else sum(i.lng for i in incs) / len(incs)
        people = sum(i.people_affected for i in incs)
        p1 = sum(1 for i in incs if i.priority == "P1")
        assigned = sum(assigned_by_incident.get(i.id, 0) for i in incs)
        near = [r for r in available if haversine_m(lat, lng, r.lat, r.lng) <= 5000]
        amb = sum(1 for r in near if r.type == "AMBULANCE")
        shelter_near = next(
            (
                s
                for s in sorted(shelters, key=lambda s: haversine_m(lat, lng, s.lat, s.lng))
                if s.current_occupancy < s.capacity
            ),
            None,
        )
        need = people + 10 * p1 + 3 * len(incs)
        uncovered_p1 = sum(1 for i in incs if i.priority == "P1" and assigned_by_incident.get(i.id, 0) == 0)
        if uncovered_p1 or (need >= 10 and assigned == 0 and not near):
            level = "HIGH"
        elif need >= 5 and assigned < max(1, len(incs) // 2):
            level = "MODERATE"
        else:
            level = "COVERED"
        out.append(
            {
                "area": area,
                "lat": lat,
                "lng": lng,
                "peopleAffected": people,
                "activeIncidents": len(incs),
                "p1": p1,
                "uncoveredP1": uncovered_p1,
                "unitsAssigned": assigned,
                "unitsAvailableWithin5km": len(near),
                "ambulancesWithin5km": amb,
                "nearestShelter": {
                    "id": shelter_near.id,
                    "name": shelter_near.name,
                    "free": shelter_near.capacity - shelter_near.current_occupancy,
                }
                if shelter_near
                else None,
                "needScore": need,
                "level": level,
            }
        )
    order = {"HIGH": 0, "MODERATE": 1, "COVERED": 2}
    return sorted(out, key=lambda g: (order[g["level"]], -g["needScore"]))


def situation_facts(db: Session) -> dict[str, Any]:
    m = compute(db)
    open_inc = sorted(
        (i for i in db.scalars(select(Incident).where(Incident.status.in_(OPEN)))),
        key=lambda i: ({"P1": 0, "P2": 1, "P3": 2}[i.priority], -i.priority_score),
    )
    assigned = Counter(
        a.incident_id
        for a in db.scalars(select(ResourceAssignment).where(ResourceAssignment.status.in_(ACTIVE_ASSIGNMENT)))
    )
    from app.models import RoadClosure

    closures = [c.road_name for c in db.scalars(select(RoadClosure).where(RoadClosure.status != "OPEN"))]
    return {
        "openIncidents": m["incidents"]["open"],
        "p1": m["incidents"]["p1"],
        "p2": m["incidents"]["p2"],
        "p3": m["incidents"]["p3"],
        "unverified": m["incidents"]["unverified"],
        "stale": m["incidents"]["stale"],
        "unassignedP1": m["incidents"]["unassignedP1"],
        "topIncidents": [
            {
                "id": i.id,
                "type": i.type,
                "area": i.area,
                "priority": i.priority,
                "reasons": [f["label"] for f in i.priority_factors[:3]],
                "assigned": assigned.get(i.id, 0),
            }
            for i in open_inc[:5]
        ],
        "gaps": [g for g in response_gaps(db) if g["level"] == "HIGH"][:3],
        "closures": list(dict.fromkeys(closures)),
        "shelterOccupancyPct": m["shelters"]["occupancyPct"],
        "sheltersNearCapacity": m["shelters"]["nearCapacity"],
        "resourcesAvailable": m["resources"]["available"],
        "network": m["network"]["state"],
        "queued": m["messages"]["queuedInField"],
    }
