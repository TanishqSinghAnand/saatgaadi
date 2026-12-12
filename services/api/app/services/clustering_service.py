"""Duplicate detection: decide whether a new report describes an existing incident.

Deterministic weighted score over spatial proximity, temporal proximity, incident
type compatibility and text similarity. Every decision is stored in
incident_clusters with its factors so operators can see why reports were merged.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Incident, IncidentReport
from app.services.geo import haversine_m

MERGE_THRESHOLD = 0.55
TIME_WINDOW = timedelta(hours=6)
ROAD_TYPES = {"FLOODED_ROAD", "ROAD_BLOCKAGE"}
WEIGHTS = {"distance": 0.45, "time": 0.2, "type": 0.25, "text": 0.1}

_RELATED: dict[frozenset[str], float] = {
    frozenset({"FLOOD", "PERSON_TRAPPED"}): 0.7,
    frozenset({"BUILDING_COLLAPSE", "PERSON_TRAPPED"}): 0.7,
    frozenset({"FIRE", "PERSON_TRAPPED"}): 0.6,
    frozenset({"MEDICAL_EMERGENCY", "PERSON_TRAPPED"}): 0.6,
    frozenset({"FLOODED_ROAD", "ROAD_BLOCKAGE"}): 0.8,
    frozenset({"LANDSLIDE", "ROAD_BLOCKAGE"}): 0.6,
    frozenset({"FIRE", "MEDICAL_EMERGENCY"}): 0.4,
    frozenset({"WATER_SHORTAGE", "FOOD_SHORTAGE"}): 0.3,
}
_STOP = {
    "the", "a", "an", "is", "are", "in", "on", "at", "of", "and", "to", "near", "there", "we", "i", "my", "our", "it",
    "with", "please", "help", "hai", "mein", "ke", "ki", "ka", "se", "was", "has", "have", "been", "from", "for",
}  # fmt: skip


def type_compat(a: str, b: str) -> float:
    if a == b:
        return 1.0
    return _RELATED.get(frozenset({a, b}), 0.0)


def radius_for(report_type: str) -> float:
    return 300.0 if report_type in ROAD_TYPES else 400.0


def _tokens(text: str | None) -> set[str]:
    return {t for t in re.findall(r"[\w']+", (text or "").lower()) if len(t) > 2 and t not in _STOP}


def text_similarity(a: str | None, b: str | None) -> float:
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


@dataclass
class ClusterDecision:
    incident: Incident | None
    score: float
    factors: dict[str, Any]


def _bbox_candidates(db: Session, lat: float, lng: float, radius_m: float) -> list[Incident]:
    dlat = radius_m / 110_540
    dlng = radius_m / (111_320 * 0.86)
    return list(
        db.scalars(
            select(Incident).where(
                Incident.status.notin_(("RESOLVED", "CLOSED")),
                Incident.lat.between(lat - dlat, lat + dlat),
                Incident.lng.between(lng - dlng, lng + dlng),
            )
        )
    )


def find_cluster(db: Session, report: IncidentReport, reported_at: datetime) -> ClusterDecision:
    radius = radius_for(report.type)
    best = ClusterDecision(None, 0.0, {})
    for inc in _bbox_candidates(db, report.lat, report.lng, radius):
        compat = type_compat(report.type, inc.type)
        if compat == 0:
            continue
        # Road reports and people-in-danger reports never merge across categories.
        if (report.type in ROAD_TYPES) != (inc.type in ROAD_TYPES):
            continue
        dt = abs((reported_at - inc.last_report_at).total_seconds())
        if dt > TIME_WINDOW.total_seconds():
            continue
        d = haversine_m(report.lat, report.lng, inc.lat, inc.lng)
        if d > radius:
            continue
        dist_score = max(0.0, 1 - d / radius)
        time_score = max(0.0, 1 - dt / TIME_WINDOW.total_seconds())
        text_score = text_similarity(report.description, f"{inc.title} {inc.description or ''}")
        score = (
            WEIGHTS["distance"] * dist_score
            + WEIGHTS["time"] * time_score
            + WEIGHTS["type"] * compat
            + WEIGHTS["text"] * text_score
        )
        if score > best.score:
            best = ClusterDecision(
                inc,
                round(score, 3),
                {
                    "distanceM": round(d),
                    "minutesApart": round(dt / 60, 1),
                    "typeCompatibility": compat,
                    "textSimilarity": round(text_score, 2),
                    "weights": WEIGHTS,
                    "threshold": MERGE_THRESHOLD,
                },
            )
    if best.incident is not None and best.score >= MERGE_THRESHOLD:
        return best
    return ClusterDecision(
        None, best.score, {**best.factors, "bestCandidate": best.incident.id if best.incident else None}
    )
