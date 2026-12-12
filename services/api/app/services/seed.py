"""Demo seeding and RESET DEMO.

All operational records are SYNTHETIC (is_demo=True) and come from
data/demo/scenario_chandigarh_flood.json. Seeded reports go through the real ingestion
pipeline, so clustering, verification, triage and road closures are computed exactly
as they would be for live reports.
"""

from __future__ import annotations

import logging
import re
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import log_event
from app.core.security import hash_password
from app.core.timeutil import new_id, utcnow
from app.db.types import linestring_wkt, multipolygon_wkt, point_wkt, polygon_wkt
from app.models import (
    Alert,
    AuditLog,
    Counter,
    Device,
    EvacuationRoute,
    Facility,
    FamilyContact,
    Hazard,
    Incident,
    IncidentCluster,
    IncidentEvent,
    IncidentReport,
    Media,
    Message,
    MessageRelay,
    MissingPerson,
    MissingPersonSighting,
    Need,
    NetworkStateLog,
    Resource,
    ResourceAssignment,
    Responder,
    ResponderStatus,
    Road,
    RoadClosure,
    Role,
    SafetyCheckin,
    Shelter,
    ShelterCheckin,
    SimulationState,
    SyncEvent,
    User,
)
from app.services import field_service
from app.services.ai_service import rules_only
from app.services.alert_service import create_alert
from app.services.geo import area_name, demo_hazard_zones, facilities_data, scenario
from app.services.incident_service import ReportInput, ingest_report
from app.services.ops_context import current_model
from app.services.resource_service import create_assignment, update_assignment_status
from app.services.routing_service import get_graph, plan_evacuation
from app.services.serializers import shelter_dict
from app.services.simulation_service import initial_mesh, invalidate_network_cache

log = logging.getLogger("disasteros.seed")

ROLES = [
    ("CITIZEN", "Member of the public", ["sos", "report", "alerts.read", "shelters.read", "family", "missing.report"]),
    (
        "RESPONDER",
        "Field responder / rescue unit",
        ["missions", "report", "verify", "missing.details", "resources.update"],
    ),
    (
        "COMMAND_CENTER",
        "Command centre operator",
        ["incidents.manage", "assign", "alerts.manage", "simulation", "audit.read"],
    ),
    ("ADMIN", "Administrator", ["*"]),
]

# FK-safe deletion order for RESET DEMO (users, roles, devices and roads are kept).
MUTABLE = [
    MessageRelay,
    Message,
    SyncEvent,
    IncidentEvent,
    IncidentCluster,
    ResourceAssignment,
    ResponderStatus,
    IncidentReport,
    RoadClosure,
    Incident,
    ShelterCheckin,
    Need,
    Shelter,
    MissingPersonSighting,
    MissingPerson,
    SafetyCheckin,
    FamilyContact,
    Resource,
    Responder,
    Alert,
    Hazard,
    Facility,
    EvacuationRoute,
    NetworkStateLog,
    SimulationState,
    Counter,
    AuditLog,
    Media,
]


def user_id_for(email: str) -> str:
    return "usr-" + re.sub(r"[^a-z0-9]+", "-", email.split("@")[0].lower())


def seed_roles(db: Session) -> None:
    for name, desc, perms in ROLES:
        role = db.get(Role, name)
        if role is None:
            db.add(Role(name=name, description=desc, permissions=perms))
    db.flush()


def seed_roads(db: Session) -> int:
    if db.scalar(select(func.count()).select_from(Road)):
        return 0
    g = get_graph()
    rows = [
        Road(
            id=e.id,
            name=e.name[:160],
            road_class=e.road_class,
            length_m=e.length_m,
            speed_kph=e.speed_kph,
            geometry=linestring_wkt(e.points),
        )
        for e in g.edges
    ]
    db.add_all(rows)
    db.flush()
    return len(rows)


def seed_users(db: Session) -> dict[str, User]:
    sc = scenario()
    pw = hash_password(get_settings().demo_password or sc["demoPassword"])
    out: dict[str, User] = {}
    for u in sc["users"]:
        uid = user_id_for(u["email"])
        user = db.get(User, uid) or db.scalar(select(User).where(User.email == u["email"]))
        if user is None:
            user = User(id=uid, email=u["email"], password_hash=pw, created_at=utcnow())
            db.add(user)
        user.name = u["name"]
        user.role = u["role"]
        user.responder_id = u.get("responder")
        user.phone = u.get("phone")
        home = u.get("home")
        user.home_lat, user.home_lng = (home[0], home[1]) if home else (None, None)
        user.is_demo = True
        user.is_active = True
        out[u["email"]] = user
    db.flush()
    return out


def clear_mutable(db: Session) -> None:
    for model in MUTABLE:
        db.execute(delete(model))
    db.execute(delete(Device).where(Device.is_simulated.is_(True)))
    db.flush()


def seed_demo(db: Session, now: datetime | None = None) -> dict[str, Any]:
    """Create the full synthetic Chandigarh flood scenario. Expects mutable tables to be empty."""
    now = now or utcnow()
    sc = scenario()
    at = lambda minutes: now + timedelta(minutes=minutes)  # noqa: E731
    with rules_only():
        seed_roles(db)
        roads = seed_roads(db)
        users = seed_users(db)
        user_by_responder = {u.responder_id: u for u in users.values() if u.responder_id}

        # simulation state first: services read the network state
        db.add(
            SimulationState(
                id=1,
                mesh=initial_mesh(),
                log=[],
                network_state="ONLINE",
                gateway_available=True,
                network_changed_at=now,
                reset_at=now,
            )
        )
        db.add(NetworkStateLog(id=new_id("NET"), state="ONLINE", gateway_available=True, at=now, actor_label="seed"))
        invalidate_network_cache()

        # facilities: hospitals (synthetic bed counts), fire + police stations from OSM
        fac = facilities_data()
        for h in sc["hospitals"]:
            f = next((x for x in fac if x["name"] == h["match"]), None)
            if f:
                db.add(
                    Facility(
                        id=f["id"],
                        kind="hospital",
                        name=f["name"],
                        short_name=h["short"],
                        lat=f["lat"],
                        lng=f["lng"],
                        location=point_wkt(f["lat"], f["lng"]),
                        area=f["area"],
                        beds_available=h["beds"],
                        trauma=h["trauma"],
                        is_demo=True,
                    )
                )
        for f in fac:
            if f["kind"] in ("fire_station", "police"):
                db.add(
                    Facility(
                        id=f["id"],
                        kind=f["kind"],
                        name=f["name"],
                        lat=f["lat"],
                        lng=f["lng"],
                        location=point_wkt(f["lat"], f["lng"]),
                        area=f["area"],
                        is_demo=True,
                    )
                )

        for s in sc["shelters"]:
            db.add(
                Shelter(
                    id=s["id"], name=s["name"], lat=s["lat"], lng=s["lng"], location=point_wkt(s["lat"], s["lng"]),
                    capacity=s["capacity"], current_occupancy=s["occupancy"], base_occupancy=s["occupancy"],
                    water_level=s["water"], food_level=s["food"], medical_kit_level=s["medical"],
                    accessibility=s["accessible"], medical_support=s["medicalSupport"],
                    status="FULL" if s["occupancy"] >= s["capacity"] else "OPEN", updated_at=now, is_demo=True,
                )
            )  # fmt: skip

        for z in demo_hazard_zones():
            geom = z["geometry"]
            wkt = (
                polygon_wkt(geom["coordinates"]) if geom["type"] == "Polygon" else multipolygon_wkt(geom["coordinates"])
            )
            p = z["properties"]
            db.add(
                Hazard(
                    id=p["id"],
                    name=p["name"],
                    hazard_type=p["hazardType"],
                    severity=p["severity"],
                    description=p["description"],
                    geojson=geom,
                    geometry=wkt,
                    active=True,
                    source="SIMULATION",
                    updated_at=now,
                    is_demo=True,
                )
            )

        res_by_id = {r["id"]: r for r in sc["resources"]}
        for r in sc["resources"]:
            db.add(
                Resource(
                    id=r["id"], name=r["name"], type=r["type"], status="AVAILABLE", lat=r["lat"], lng=r["lng"],
                    location=point_wkt(r["lat"], r["lng"]), home_lat=r["lat"], home_lng=r["lng"], base=r.get("base"),
                    skills=r.get("skills", []), equipment=r.get("equipment", []), quantity=r.get("quantity"), unit=r.get("unit"),
                    crew=r.get("crew"), note=r.get("note"), updated_at=now, is_demo=True,
                )
            )  # fmt: skip
        for rsp in sc["responders"]:
            res = res_by_id.get(rsp["resource"], {})
            u = user_by_responder.get(rsp["id"])
            db.add(
                Responder(
                    id=rsp["id"],
                    callsign=rsp["callsign"],
                    unit_type=rsp["unitType"],
                    user_id=u.id if u else None,
                    resource_id=rsp["resource"],
                    status="AVAILABLE",
                    lat=res.get("lat"),
                    lng=res.get("lng"),
                    skills=res.get("skills", []),
                    last_seen_at=now,
                    is_demo=True,
                )
            )
        db.flush()
        for rsp in sc["responders"]:
            r = db.get(Resource, rsp["resource"])
            if r:
                r.responder_id = rsp["id"]
        for r in sc["resources"]:
            if r.get("status") == "UNAVAILABLE":
                db.get(Resource, r["id"]).status = "UNAVAILABLE"  # type: ignore[union-attr]

        g = get_graph()
        closure_ids: dict[str, str] = {}
        for c in sc["roadClosures"]:
            db.add(
                RoadClosure(
                    id=c["id"], road_name=c["roadName"], lat=c["lat"], lng=c["lng"], location=point_wkt(c["lat"], c["lng"]),
                    radius_m=c["radiusM"], status=c["status"], reason=c["reason"], source=c["source"], reported_at=at(c["reportedAt"]),
                    verified_at=at(c["verifiedAt"]) if c.get("verifiedAt") is not None else None,
                    edge_ids=g.edges_for_closure(c["lat"], c["lng"], c["radiusM"], c["roadName"]), updated_at=now, is_demo=True,
                )
            )  # fmt: skip
            if c.get("incident"):
                closure_ids[c["incident"]] = c["id"]
        db.flush()

        for a in sc["alerts"]:
            alert = create_alert(
                db,
                {
                    **a,
                    "effectiveAt": at(a["effectiveAt"]).isoformat(),
                    "expiresAt": at(a["expiresAt"]).isoformat(),
                    "isDemo": True,
                },
                None,
                simulated=True,
            )
            alert.status = a["status"]

        incidents: dict[str, Incident] = {}
        for inc in sc["incidents"]:
            incident: Incident | None = None
            for idx, r in enumerate(inc["reports"]):
                rsp = next((x for x in sc["responders"] if x["id"] == r.get("responder")), None)
                ru = user_by_responder.get(r.get("responder"))
                label = (
                    rsp["callsign"]
                    if rsp
                    else ("Traffic police (official)" if r["source"] == "OFFICIAL" else "Citizen (demo)")
                )
                res = ingest_report(
                    db,
                    ReportInput(
                        type=inc["type"], lat=inc["lat"], lng=inc["lng"], description=r["text"], source=r["source"],
                        people_affected=r.get("people"), injured=r.get("injured"), vulnerable=bool(r.get("vulnerable")),
                        isolated=bool(r.get("isolated")), road_claim=r.get("roadStatus"), reporter_label=label,
                        reporter_user_id=ru.id if ru else None, responder_id=r.get("responder"), reported_at=at(r["at"]),
                        title=inc["title"] if idx == 0 else None, is_demo=True,
                    ),
                    now=at(r["at"]),
                )  # fmt: skip
                incident = res.incident
            if incident is None:
                continue
            incidents[inc["key"]] = incident
            for a in inc.get("assign", []):
                resource = db.get(Resource, a["resource"])
                if resource is None:
                    continue
                t0 = at(a["at"])
                asg = create_assignment(db, incident, resource, None, False, None, now=t0, actor="Demo Operator (seed)")
                incident.priority_confirmed = True
                incident.priority_confirmed_by = "Demo Operator (seed)"
                steps = ["ACCEPTED", "EN_ROUTE"] + (["ON_SCENE", "RESOLVED"] if a["status"] == "RESOLVED" else [])
                for k, st in enumerate(steps):
                    t = t0 + timedelta(minutes=2 + 4 * k)
                    if st == "RESOLVED" and a.get("resolvedAt") is not None:
                        t = at(a["resolvedAt"])
                    update_assignment_status(
                        db, asg, st, actor=f"{asg.responder_id or resource.name} (seed)", reported_at=t
                    )
            if inc.get("status") == "RESOLVED" and incident.resolved_at:
                last = max(
                    (at(a["resolvedAt"]) for a in inc.get("assign", []) if a.get("resolvedAt") is not None),
                    default=None,
                )
                if last:
                    incident.resolved_at = last
        db.flush()

        for n in sc["needs"]:
            need = field_service.create_need(db, {**n, "shelterId": n.get("shelter")}, None, need_id=new_id("NED"))
            need.created_at = need.updated_at = at(n["at"])
            need.is_demo = True

        reporters = {u.email: u for u in users.values()}
        for mp in sc["missingPersons"]:
            rep = reporters.get(mp["reporter"])
            m = field_service.create_missing_person(
                db,
                {**mp, "lastKnownLat": mp["lat"], "lastKnownLng": mp["lng"], "lastSeenAt": at(mp["lastSeenAt"])},
                rep.id if rep else None,
                mp_id=mp["id"],
            )
            m.is_demo = True
            m.status = mp["status"]
            m.resolution = mp.get("resolution")
            for s in mp.get("sightings", []):
                sg = field_service.add_sighting(
                    db,
                    m,
                    {"lat": s["lat"], "lng": s["lng"], "seenAt": at(s["at"]), "description": s["description"]},
                    None,
                )
                sg.status = s["status"]
            m.status = mp["status"]

        for f in sc["family"]:
            owner, contact = reporters[f["owner"]], reporters[f["contact"]]
            db.add(
                FamilyContact(
                    id=new_id("FAM"),
                    owner_user_id=owner.id,
                    contact_user_id=contact.id,
                    contact_email=contact.email,
                    name=contact.name,
                    relation=f.get("relation"),
                )
            )
            if f.get("mutual"):
                db.add(
                    FamilyContact(
                        id=new_id("FAM"),
                        owner_user_id=contact.id,
                        contact_user_id=owner.id,
                        contact_email=owner.email,
                        name=owner.name,
                        relation="Family",
                    )
                )
        for s in sc["safetyCheckins"]:
            u = reporters[s["user"]]
            db.add(
                SafetyCheckin(
                    id=new_id("SAF"),
                    user_id=u.id,
                    status=s["status"],
                    lat=s["lat"],
                    lng=s["lng"],
                    area=area_name(s["lat"], s["lng"]),
                    note=s.get("note"),
                    created_at=at(s["at"]),
                )
            )
        db.flush()

        # Pre-computed evacuation corridors (map layer) from the main flood-affected localities.
        model, hazards = current_model(db)
        shelters = [shelter_dict(s) for s in db.scalars(select(Shelter))]
        origins = [
            ("Daria", 30.699, 76.8148),
            ("Kishangarh", 30.7344, 76.8282),
            ("Zirakpur", 30.6557, 76.8201),
            ("Panchkula Sector 24", 30.6681, 76.8792),
        ]
        corridors = 0
        for label, lat, lng in origins:
            plan = plan_evacuation(model, hazards, lat, lng, shelters, people=4)
            best = plan["best"]
            if not best:
                continue
            r = best["route"]
            db.add(
                EvacuationRoute(
                    id=new_id("EVR"), name=f"{label} -> {best['shelter']['name']}", origin_label=label, origin_lat=lat, origin_lng=lng,
                    shelter_id=best["shelter"]["id"], coordinates=r["geometry"], geometry=linestring_wkt([(c[1], c[0]) for c in r["geometry"]]),
                    distance_m=r["distanceM"], eta_min=r["etaMin"], via=r["viaSummary"][:300], computed_at=now,
                )
            )  # fmt: skip
            corridors += 1
        db.flush()
    summary = {
        "roadsSeeded": roads,
        "users": len(users),
        "incidents": db.scalar(select(func.count()).select_from(Incident)),
        "reports": db.scalar(select(func.count()).select_from(IncidentReport)),
        "resources": db.scalar(select(func.count()).select_from(Resource)),
        "shelters": db.scalar(select(func.count()).select_from(Shelter)),
        "closures": db.scalar(select(func.count()).select_from(RoadClosure)),
        "evacuationCorridors": corridors,
    }
    log_event(log, "demo seeded", counts=summary)
    return summary


def reset_demo(db: Session, user: User | None) -> dict[str, Any]:
    clear_mutable(db)
    summary = seed_demo(db)
    db.add(
        AuditLog(
            id=new_id("AUD"),
            actor_user_id=user.id if user else None,
            actor_label=user.name if user else "system",
            action="demo.reset",
            entity_type="system",
            entity_id=None,
            details=summary,
            created_at=utcnow(),
        )
    )
    return summary


def ensure_seeded(db: Session) -> bool:
    """Seed on first start (empty database). Returns True if seeding happened."""
    if db.scalar(select(func.count()).select_from(User)):
        seed_roles(db)
        return False
    seed_demo(db)
    return True
