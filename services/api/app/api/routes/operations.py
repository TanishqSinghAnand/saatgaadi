"""Resources, responders (missions), shelters, needs and road closures."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import COMMAND, FIELD_STAFF, api_error, get_current_user, require_roles
from app.core.timeutil import new_id, utcnow
from app.db.base import get_db
from app.db.types import point_wkt
from app.models import Incident, Need, Resource, ResourceAssignment, Responder, RoadClosure, Shelter, User
from app.schemas.requests import (
    MissionStatusIn,
    NeedFulfilIn,
    NeedIn,
    ResourceIn,
    ResourcePatchIn,
    RoadClosureIn,
    ShelterCheckinIn,
    ShelterPatchIn,
)
from app.services import field_service, resource_service
from app.services.audit import audit
from app.services.geo import haversine_m
from app.services.ops_context import hazard_at
from app.services.routing_service import get_graph
from app.services.serializers import (
    assignment_dict,
    closure_dict,
    incident_dict,
    need_dict,
    resource_dict,
    responder_dict,
    shelter_dict,
)
from app.services.sync_service import apply_resource_update
from app.services.uow import commit, queue_event

router = APIRouter()


# ------------------------------------------------------------------ resources
@router.get("/resources", tags=["resources"])
def list_resources(
    _: User = Depends(require_roles(*FIELD_STAFF)), db: Session = Depends(get_db)
) -> list[dict[str, Any]]:
    return [resource_dict(r) for r in db.scalars(select(Resource).order_by(Resource.type, Resource.name))]


@router.post("/resources", status_code=201, tags=["resources"])
def create_resource(
    body: ResourceIn, user: User = Depends(require_roles(*COMMAND)), db: Session = Depends(get_db)
) -> dict[str, Any]:
    if db.get(Resource, body.id):
        raise api_error(409, "EXISTS", f"resource {body.id} already exists")
    r = Resource(
        id=body.id, name=body.name, type=body.type, status="AVAILABLE", lat=body.lat, lng=body.lng, location=point_wkt(body.lat, body.lng),
        home_lat=body.lat, home_lng=body.lng, base=body.base, skills=body.skills, equipment=body.equipment, quantity=body.quantity,
        unit=body.unit, crew=body.crew, updated_at=utcnow(),
    )  # fmt: skip
    db.add(r)
    audit(db, user, "resource.created", "resource", r.id, {"type": r.type})
    queue_event(db, "RESOURCE_STATUS_UPDATED", resource_dict(r))
    commit(db)
    return resource_dict(r)


@router.patch("/resources/{resource_id}", tags=["resources"])
def patch_resource(
    resource_id: str,
    body: ResourcePatchIn,
    user: User = Depends(require_roles(*FIELD_STAFF)),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    r = db.get(Resource, resource_id)
    if r is None:
        raise api_error(404, "NOT_FOUND", "resource not found")
    if body.status and r.current_assignment_id and body.status != "RESERVED":
        raise api_error(409, "ON_MISSION", "resource is on a mission; update the mission instead")
    payload = body.model_dump(exclude_none=True, by_alias=True)
    out = apply_resource_update(db, r, payload, utcnow(), user)
    if body.lat is not None and body.lng is not None:
        r.lat, r.lng = body.lat, body.lng
        r.location = point_wkt(body.lat, body.lng)
    audit(db, user, "resource.updated", "resource", r.id, {k: v for k, v in payload.items() if k != "note"})
    commit(db)
    return {**resource_dict(r), "sync": out}


# ------------------------------------------------------------------ responders + missions
@router.get("/responders", tags=["responders"])
def list_responders(_: User = Depends(require_roles(*COMMAND)), db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    out = []
    for r in db.scalars(select(Responder).order_by(Responder.callsign)):
        d = responder_dict(r)
        d["humanOperated"] = r.user_id is not None
        a = db.get(ResourceAssignment, r.current_assignment_id) if r.current_assignment_id else None
        d["currentMission"] = assignment_dict(a, db.get(Resource, a.resource_id)) if a else None
        out.append(d)
    return out


@router.get("/responders/me/missions", tags=["responders"])
def my_missions(
    user: User = Depends(require_roles("RESPONDER")), db: Session = Depends(get_db)
) -> list[dict[str, Any]]:
    if not user.responder_id:
        return []
    out = []
    for a in resource_service.missions_for(db, user.responder_id):
        inc = db.get(Incident, a.incident_id)
        out.append(
            {**assignment_dict(a, db.get(Resource, a.resource_id)), "incident": incident_dict(inc) if inc else None}
        )
    return out


@router.post("/responders/status", tags=["responders"])
def responder_status(
    body: MissionStatusIn, user: User = Depends(require_roles("RESPONDER", *COMMAND)), db: Session = Depends(get_db)
) -> dict[str, Any]:
    """Online mission update. Offline clients send the same thing as a RESPONDER_STATUS packet."""
    a = db.get(ResourceAssignment, body.assignment_id)
    if a is None:
        raise api_error(404, "NOT_FOUND", "assignment not found")
    if user.role == "RESPONDER" and a.responder_id != user.responder_id:
        raise api_error(403, "FORBIDDEN", "not your mission")
    rsp = db.get(Responder, a.responder_id) if a.responder_id else None
    actor = rsp.callsign if rsp and user.role == "RESPONDER" else user.name
    out = resource_service.update_assignment_status(
        db, a, body.status, actor, user, body.reported_at, None, body.lat, body.lng, body.note
    )
    commit(db)
    return out


# ------------------------------------------------------------------ shelters
@router.get("/shelters", tags=["shelters"])
def list_shelters(_: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    out = []
    for s in db.scalars(select(Shelter).order_by(Shelter.name)):
        hz = hazard_at(db, s.lat, s.lng)
        out.append(shelter_dict(s, hz.id if hz else None))
    return out


@router.post("/shelters/checkin", tags=["shelters"])
def shelter_checkin(
    body: ShelterCheckinIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    s = db.get(Shelter, body.shelter_id)
    if s is None:
        raise api_error(404, "NOT_FOUND", "shelter not found")
    if s.status in ("CLOSED", "UNSAFE") and body.direction == "IN":
        raise api_error(409, "SHELTER_UNAVAILABLE", f"shelter is {s.status}")
    try:
        out = field_service.shelter_checkin(db, s, body.people, body.direction, user.id, checkin_id=body.client_id)
    except ValueError as exc:
        raise api_error(422, "INVALID", str(exc)) from exc
    commit(db)
    return out


@router.patch("/shelters/{shelter_id}", tags=["shelters"])
def patch_shelter(
    shelter_id: str,
    body: ShelterPatchIn,
    user: User = Depends(require_roles(*FIELD_STAFF)),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    s = db.get(Shelter, shelter_id)
    if s is None:
        raise api_error(404, "NOT_FOUND", "shelter not found")
    if body.base_version is not None and body.base_version != s.version:
        raise api_error(409, "VERSION_CONFLICT", f"shelter changed (server version {s.version}); reload and retry")
    for k, v in body.model_dump(exclude_none=True, exclude={"base_version"}).items():
        setattr(s, k, v)
    if body.status is None:
        s.status = field_service.shelter_status_for(s)
    s.version += 1
    s.updated_at = utcnow()
    audit(db, user, "shelter.updated", "shelter", s.id, body.model_dump(exclude_none=True))
    queue_event(db, "SHELTER_UPDATED", shelter_dict(s), ("command", "responders"))
    commit(db)
    return shelter_dict(s)


# ------------------------------------------------------------------ needs / relief
@router.get("/needs", tags=["needs"])
def list_needs(_: User = Depends(require_roles(*FIELD_STAFF)), db: Session = Depends(get_db)) -> dict[str, Any]:
    needs = list(db.scalars(select(Need).order_by(Need.created_at.desc())))
    resources = list(
        db.scalars(select(Resource).where(Resource.type.in_(("WATER", "FOOD", "MEDICAL_KIT", "GENERATOR", "BLANKET"))))
    )
    need_to_res = {"WATER": "WATER", "FOOD": "FOOD", "MEDICINE": "MEDICAL_KIT", "POWER": "GENERATOR"}
    areas: dict[str, dict[str, Any]] = {}
    for n in needs:
        if n.status in ("FULFILLED", "CANCELLED"):
            continue
        a = areas.setdefault(
            n.area or "Unknown", {"area": n.area or "Unknown", "lat": n.lat, "lng": n.lng, "items": {}}
        )
        item = a["items"].setdefault(
            n.type, {"type": n.type, "unit": n.unit, "required": 0.0, "requests": 0, "available": 0.0}
        )
        item["required"] += n.quantity - n.fulfilled_quantity
        item["requests"] += 1
    for a in areas.values():
        for item in a["items"].values():
            rtype = need_to_res.get(item["type"])
            if rtype:
                item["available"] = sum(
                    (r.quantity or 0)
                    for r in resources
                    if r.type == rtype
                    and r.status == "AVAILABLE"
                    and haversine_m(a["lat"], a["lng"], r.lat, r.lng) <= 5000
                )
        a["items"] = list(a["items"].values())
    return {"needs": [need_dict(n) for n in needs], "byArea": sorted(areas.values(), key=lambda a: -len(a["items"]))}


@router.post("/needs", status_code=201, tags=["needs"])
def create_need(body: NeedIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict[str, Any]:
    n = field_service.create_need(db, body.model_dump(by_alias=True), user.id)
    commit(db)
    return need_dict(n)


@router.post("/needs/{need_id}/fulfil", tags=["needs"])
def fulfil_need(
    need_id: str, body: NeedFulfilIn, user: User = Depends(require_roles(*FIELD_STAFF)), db: Session = Depends(get_db)
) -> dict[str, Any]:
    n = db.get(Need, need_id)
    if n is None:
        raise api_error(404, "NOT_FOUND", "need not found")
    n.fulfilled_quantity = min(n.quantity, n.fulfilled_quantity + body.quantity)
    n.status = "FULFILLED" if n.fulfilled_quantity >= n.quantity else "PARTIAL"
    n.updated_at = utcnow()
    audit(db, user, "need.fulfilled", "need", n.id, {"quantity": body.quantity, "type": n.type})
    queue_event(db, "NEED_UPDATED", need_dict(n))
    commit(db)
    return need_dict(n)


# ------------------------------------------------------------------ road closures
@router.get("/road-closures", tags=["map"])
def list_closures(_: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    return [closure_dict(c) for c in db.scalars(select(RoadClosure).order_by(RoadClosure.updated_at.desc()))]


@router.post("/road-closures", status_code=201, tags=["map"])
def create_closure(
    body: RoadClosureIn, user: User = Depends(require_roles(*FIELD_STAFF)), db: Session = Depends(get_db)
) -> dict[str, Any]:
    edges = get_graph().edges_for_closure(body.lat, body.lng, body.radius_m, body.road_name)
    if not edges:
        raise api_error(422, "NO_ROAD", "no mapped road segment within the radius")
    c = RoadClosure(
        id=new_id("RC"), road_name=body.road_name, lat=body.lat, lng=body.lng, location=point_wkt(body.lat, body.lng), radius_m=body.radius_m,
        status=body.status, reason=body.reason, source="RESPONDER" if user.role == "RESPONDER" else "OFFICIAL", reported_at=utcnow(),
        verified_at=utcnow(), verified_by=user.name, edge_ids=edges, updated_at=utcnow(),
    )  # fmt: skip
    db.add(c)
    audit(db, user, "road_closure.created", "road_closure", c.id, {"road": c.road_name, "status": c.status})
    queue_event(db, "ROAD_CLOSURE_UPDATED", closure_dict(c), ("command", "responders"))
    commit(db)
    return closure_dict(c)


@router.post("/road-closures/{closure_id}/status", tags=["map"])
def closure_status(
    closure_id: str,
    body: dict[str, str],
    user: User = Depends(require_roles(*FIELD_STAFF)),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    c = db.get(RoadClosure, closure_id)
    if c is None:
        raise api_error(404, "NOT_FOUND", "closure not found")
    status = body.get("status")
    if status not in ("CLOSED", "UNCERTAIN", "OPEN"):
        raise api_error(422, "INVALID", "status must be CLOSED, UNCERTAIN or OPEN")
    c.status = status
    c.verified_at = utcnow()
    c.verified_by = user.name
    c.updated_at = utcnow()
    audit(db, user, "road_closure.status", "road_closure", c.id, {"status": status})
    queue_event(db, "ROAD_CLOSURE_UPDATED", closure_dict(c), ("command", "responders"))
    commit(db)
    return closure_dict(c)
