"""Current operating picture used by routing, triage and allocation: active hazards + closures."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Hazard, RoadClosure
from app.services.geo import point_in_geometry
from app.services.routing_service import ClosureInput, HazardInput, HazardModel, model_for

SEVERITY_ORDER = {"EXTREME": 4, "SEVERE": 3, "MODERATE": 2, "MINOR": 1, "UNKNOWN": 0}


def active_hazards(db: Session) -> list[Hazard]:
    return list(db.scalars(select(Hazard).where(Hazard.active.is_(True))))


def hazard_inputs(db: Session) -> list[HazardInput]:
    return [HazardInput(h.id, h.name, h.severity, h.geojson) for h in active_hazards(db)]


def closure_effective_status(c: RoadClosure) -> str:
    """UNCERTAIN closures are treated as BLOCKED until a responder verifies (safety first)."""
    return "OPEN" if c.status == "OPEN" else "BLOCKED"


def closure_inputs(db: Session) -> list[ClosureInput]:
    return [
        ClosureInput(
            c.id, c.road_name, c.lat, c.lng, c.radius_m, closure_effective_status(c), c.reason, list(c.edge_ids or [])
        )
        for c in db.scalars(select(RoadClosure))
    ]


def current_model(db: Session) -> tuple[HazardModel, list[HazardInput]]:
    hz = hazard_inputs(db)
    return model_for(hz, closure_inputs(db)), hz


def hazard_at(db: Session, lat: float, lng: float) -> Hazard | None:
    """Most severe active hazard containing the point."""
    best: Hazard | None = None
    for h in active_hazards(db):
        if point_in_geometry(lat, lng, h.geojson) and (
            best is None or SEVERITY_ORDER.get(h.severity, 0) > SEVERITY_ORDER.get(best.severity, 0)
        ):
            best = h
    return best


def hazard_summary(h: Hazard | None) -> dict[str, Any] | None:
    return None if h is None else {"id": h.id, "name": h.name, "severity": h.severity}
