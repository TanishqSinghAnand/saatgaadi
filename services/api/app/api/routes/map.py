from __future__ import annotations

from functools import lru_cache
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import COMMAND, FIELD_STAFF, get_current_user, require_roles
from app.core.config import get_settings
from app.core.timeutil import iso, utcnow
from app.db.base import get_db
from app.models import Alert, EvacuationRoute, Facility, Hazard, Incident, Resource, RoadClosure, Shelter, User
from app.schemas.requests import EvacIn, RouteIn
from app.services import metrics_service, routing_service
from app.services.ops_context import current_model, hazard_at
from app.services.serializers import alert_dict, closure_dict, facility_dict, hazard_dict, resource_dict, shelter_dict
from app.services.simulation_service import get_state, links

router = APIRouter(tags=["map"])
OPEN = ("NEW", "TRIAGED", "ASSIGNED", "EN_ROUTE", "ON_SCENE")


@lru_cache
def _graph_meta() -> dict[str, Any]:
    g = routing_service.get_graph()
    return {"version": g.version, "attribution": g.attribution, "nodes": g.node_count, "edges": len(g.edges)}


@router.get("/map/config")
def map_config(_: User = Depends(get_current_user)) -> dict[str, Any]:
    """Map sources: optional online tiles + always-available bundled geometry (offline fallback)."""
    cfg = get_settings().map_config_dict
    return {
        "onlineTiles": cfg.get("tileUrl"),
        "attribution": cfg.get("attribution", "© OpenStreetMap contributors"),
        "offline": {"basemap": "bundled GeoJSON (data/maps/basemap.json)", "roadGraph": _graph_meta()},
        "center": [76.807, 30.713],
        "zoom": 12.5,
        "routingProvider": "osrm+offline-astar" if get_settings().osrm_url else "offline-astar",
    }


@router.get("/hazards")
def hazards(_: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    return [hazard_dict(h) for h in db.scalars(select(Hazard).where(Hazard.active.is_(True)))]


@router.get("/facilities")
def facilities(_: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    return [facility_dict(f) for f in db.scalars(select(Facility))]


@router.get("/map/layers")
def layers(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict[str, Any]:
    """Everything the operational map needs in one call (cached by clients for offline use)."""
    staff = user.role in FIELD_STAFF
    incidents = []
    for i in db.scalars(select(Incident).where(Incident.status.in_(OPEN))):
        f = {
            "id": i.id,
            "type": i.type,
            "priority": i.priority,
            "status": i.status,
            "verificationStatus": i.verification_status,
            "reportCount": i.report_count,
            "isSos": i.is_sos,
            "area": i.area,
        }
        incidents.append({**f, "lat": i.lat if staff else round(i.lat, 3), "lng": i.lng if staff else round(i.lng, 3)})
    out: dict[str, Any] = {
        "generatedAt": iso(utcnow()),
        "incidents": incidents,
        "hazards": [hazard_dict(h) for h in db.scalars(select(Hazard).where(Hazard.active.is_(True)))],
        "alerts": [alert_dict(a) for a in db.scalars(select(Alert).where(Alert.status.in_(("ACTIVE", "UPDATED"))))],
        "closures": [closure_dict(c) for c in db.scalars(select(RoadClosure))],
        "shelters": [shelter_dict(s) for s in db.scalars(select(Shelter))],
        "facilities": [facility_dict(f) for f in db.scalars(select(Facility).where(Facility.kind == "hospital"))],
        "evacuationRoutes": [
            {
                "id": e.id,
                "name": e.name,
                "shelterId": e.shelter_id,
                "coordinates": e.coordinates,
                "distanceM": e.distance_m,
                "etaMin": e.eta_min,
                "via": e.via,
            }
            for e in db.scalars(select(EvacuationRoute))
        ],
    }
    if staff:
        out["resources"] = [resource_dict(r) for r in db.scalars(select(Resource))]
        st = get_state(db)
        lk = links(st.mesh)
        out["commNodes"] = [
            {
                "id": d["id"],
                "label": d["label"],
                "lat": d["lat"],
                "lng": d["lng"],
                "gateway": d.get("gateway", False),
                "peers": lk.get(d["id"], []),
                "simulated": True,
            }
            for d in st.mesh["devices"]
            if not d.get("load")
        ]
    if user.role in COMMAND:
        out["responseGaps"] = metrics_service.response_gaps(db)
    return out


@router.post("/routing/route")
def route(body: RouteIn, _: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict[str, Any]:
    model, _h = current_model(db)
    return routing_service.route(model, body.from_lat, body.from_lng, body.to_lat, body.to_lng, body.profile)


@router.post("/evacuation/plan")
def evacuation(body: EvacIn, _: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict[str, Any]:
    model, hazards_in = current_model(db)
    shelters = []
    for s in db.scalars(select(Shelter)):
        hz = hazard_at(db, s.lat, s.lng)
        shelters.append(shelter_dict(s, hz.id if hz else None))
    return routing_service.plan_evacuation(
        model, hazards_in, body.lat, body.lng, shelters, body.people, body.needs_accessibility, body.needs_medical
    )


@router.get("/response-gaps")
def response_gaps(_: User = Depends(require_roles(*COMMAND)), db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    return metrics_service.response_gaps(db)
