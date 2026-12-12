"""Incident engine: report ingestion, clustering, aggregation, triage, verification and events.

Every important change is written as an IncidentEvent (append-only timeline), which is
what the command center's timeline, the audit trail and offline sync build on.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.timeutil import iso, new_id, utcnow
from app.models import Incident, IncidentCluster, IncidentEvent, IncidentReport, ResourceAssignment, RoadClosure, User
from app.services import verification_service
from app.services.ai_service import get_ai
from app.services.audit import actor_label, audit
from app.services.clustering_service import ROAD_TYPES, find_cluster
from app.services.geo import area_name, haversine_m
from app.services.ops_context import hazard_at
from app.services.routing_service import get_graph
from app.services.serializers import incident_dict
from app.services.triage_service import TriageInput, triage
from app.services.uow import next_counter, queue_event

TYPE_LABEL = {
    "FLOOD": "Flooding",
    "FLOODED_ROAD": "Flooded road",
    "FIRE": "Fire",
    "ROAD_BLOCKAGE": "Road blocked",
    "BUILDING_COLLAPSE": "Building collapse",
    "PERSON_TRAPPED": "People trapped",
    "MEDICAL_EMERGENCY": "Medical emergency",
    "LANDSLIDE": "Landslide",
    "MISSING_PERSON": "Missing person",
    "INFRASTRUCTURE_DAMAGE": "Infrastructure damage",
    "POWER_OUTAGE": "Power outage",
    "WATER_SHORTAGE": "Water shortage",
    "FOOD_SHORTAGE": "Food shortage",
    "OTHER": "Incident",
}
# Higher = more operationally significant (an incident takes the most significant type reported).
TYPE_RANK = {
    t: i
    for i, t in enumerate(
        reversed(
            [
                "PERSON_TRAPPED",
                "BUILDING_COLLAPSE",
                "FIRE",
                "MEDICAL_EMERGENCY",
                "LANDSLIDE",
                "FLOODED_ROAD",
                "FLOOD",
                "MISSING_PERSON",
                "ROAD_BLOCKAGE",
                "INFRASTRUCTURE_DAMAGE",
                "POWER_OUTAGE",
                "WATER_SHORTAGE",
                "FOOD_SHORTAGE",
                "OTHER",
            ]
        )
    )
}
STATUS_FROM_ASSIGNMENT = {
    "ASSIGNED": "ASSIGNED",
    "ACCEPTED": "ASSIGNED",
    "EN_ROUTE": "EN_ROUTE",
    "ON_SCENE": "ON_SCENE",
}
ASSIGNMENT_RANK = {
    "ASSIGNED": 1,
    "ACCEPTED": 2,
    "EN_ROUTE": 3,
    "ON_SCENE": 4,
    "RESOLVED": 5,
    "DECLINED": 9,
    "CANCELLED": 9,
}


@dataclass
class ReportInput:
    type: str
    lat: float
    lng: float
    description: str | None = None
    id: str | None = None
    is_sos: bool = False
    source: str = "CITIZEN"
    severity: int | None = None
    people_affected: int | None = None
    injured: int | None = None
    critical_medical: bool = False
    trapped: bool = False
    vulnerable: bool = False
    isolated: bool = False
    road_claim: str | None = None
    reporter_user_id: str | None = None
    reporter_label: str | None = None
    responder_id: str | None = None
    device_id: str | None = None
    packet_id: str | None = None
    via: str = "INTERNET"
    hop_count: int = 0
    relay_path: list[dict[str, Any]] = field(default_factory=list)
    reported_at: datetime | None = None
    language: str | None = None
    media_ids: list[str] = field(default_factory=list)
    title: str | None = None
    origin_verified: bool = False
    late: bool = False
    is_demo: bool = False
    extract: bool = True


@dataclass
class IngestResult:
    report: IncidentReport
    incident: Incident
    decision: str  # NEW_INCIDENT | MERGED
    score: float
    factors: dict[str, Any]


def add_event(
    db: Session,
    incident: Incident,
    event_type: str,
    data: dict[str, Any] | None = None,
    actor: str | None = None,
    user: User | None = None,
    occurred_at: datetime | None = None,
    packet_id: str | None = None,
    applied: bool = True,
) -> IncidentEvent:
    ev = IncidentEvent(
        id=new_id("EV"),
        incident_id=incident.id,
        type=event_type,
        actor_user_id=user.id if user else None,
        actor_label=actor or (actor_label(user) if user else "system"),
        data=data or {},
        occurred_at=occurred_at or utcnow(),
        recorded_at=utcnow(),
        packet_id=packet_id,
        applied=applied,
    )
    db.add(ev)
    return ev


def incident_reports(db: Session, incident_id: str) -> list[IncidentReport]:
    return list(
        db.scalars(
            select(IncidentReport).where(IncidentReport.incident_id == incident_id).order_by(IncidentReport.reported_at)
        )
    )


def retriage(db: Session, incident: Incident) -> tuple[str, str]:
    hz = hazard_at(db, incident.lat, incident.lng)
    incident.in_hazard_zone = hz.id if hz else None
    incident.hazard_severity = hz.severity if hz else None
    result = triage(
        TriageInput(
            type=incident.type,
            is_sos=incident.is_sos,
            people_affected=incident.people_affected,
            injured=incident.injured,
            critical_medical=incident.critical_medical,
            trapped=incident.trapped,
            vulnerable=incident.vulnerable,
            isolated=incident.isolated,
            hazard_severity=hz.severity if hz else None,
            hazard_name=hz.name if hz else None,
            reported_at=incident.last_report_at,
            verification=incident.verification_status,
        )
    )
    old = incident.suggested_priority
    incident.suggested_priority = result.priority
    incident.priority_score = result.score
    incident.priority_factors = result.factors
    if not incident.priority_confirmed:
        incident.priority = result.priority
    return old, result.priority


def recompute_status(db: Session, incident: Incident) -> str:
    if incident.status in ("RESOLVED", "CLOSED"):
        return incident.status
    active = [
        a
        for a in db.scalars(select(ResourceAssignment).where(ResourceAssignment.incident_id == incident.id))
        if a.status not in ("DECLINED", "CANCELLED", "RESOLVED")
    ]
    if active:
        top = max(active, key=lambda a: ASSIGNMENT_RANK[a.status])
        incident.status = STATUS_FROM_ASSIGNMENT.get(top.status, "ASSIGNED")
    else:
        incident.status = "TRIAGED" if incident.priority_confirmed else "NEW"
    return incident.status


def _title_for(incident_type: str, area: str | None, is_sos: bool) -> str:
    base = TYPE_LABEL.get(incident_type, "Incident")
    return f"{'SOS: ' if is_sos else ''}{base} - {area or 'unknown area'}"


def _nearest_road_name(lat: float, lng: float, max_m: float = 150) -> str | None:
    g = get_graph()
    best, best_d = None, max_m
    for n in g.nodes_within(lat, lng, max_m + 300):
        for eid in g.adjacency[n]:
            e = g.edges[eid]
            d = g.edge_distance_m(e, lat, lng)
            if d < best_d:
                best, best_d = e, d
    return best.name if best else None


def _closure_near(db: Session, lat: float, lng: float) -> RoadClosure | None:
    for c in db.scalars(select(RoadClosure)):
        if haversine_m(lat, lng, c.lat, c.lng) <= c.radius_m + 150:
            return c
    return None


def ingest_report(db: Session, inp: ReportInput, now: datetime | None = None) -> IngestResult:
    """Store a report and fold it into the operational picture. Caller commits."""
    now = now or utcnow()
    reported_at = inp.reported_at or now
    extraction = None
    if inp.extract and inp.description and inp.description.strip():
        hz = hazard_at(db, inp.lat, inp.lng)
        extraction = get_ai().extract(inp.description, is_sos=inp.is_sos, hazard_severity=hz.severity if hz else None)
        if inp.type in ("OTHER", "", None) and extraction.get("type") not in (None, "OTHER"):
            inp.type = extraction["type"]
        if inp.people_affected is None and extraction.get("peopleAffected") is not None:
            inp.people_affected = extraction["peopleAffected"]
        if inp.injured is None and extraction.get("injured") is not None:
            inp.injured = extraction["injured"]
        inp.critical_medical = inp.critical_medical or bool(extraction.get("criticalMedical"))
        inp.trapped = inp.trapped or bool(extraction.get("trapped"))
        inp.vulnerable = inp.vulnerable or bool(extraction.get("vulnerable"))
        inp.isolated = inp.isolated or bool(extraction.get("isolated"))
        inp.road_claim = inp.road_claim or extraction.get("roadClaim")
        inp.language = inp.language or extraction.get("language")
    if inp.type == "PERSON_TRAPPED":
        inp.trapped = True

    report = IncidentReport(
        id=inp.id or new_id("RPT"),
        type=inp.type,
        is_sos=inp.is_sos,
        source=inp.source,
        description=inp.description,
        lat=inp.lat,
        lng=inp.lng,
        location=None,
        severity=inp.severity,
        people_affected=max(0, inp.people_affected or 0),
        injured=max(0, inp.injured or 0),
        critical_medical=inp.critical_medical,
        trapped=inp.trapped,
        vulnerable=inp.vulnerable,
        isolated=inp.isolated,
        road_claim=inp.road_claim,
        reporter_user_id=inp.reporter_user_id,
        reporter_label=inp.reporter_label,
        responder_id=inp.responder_id,
        device_id=inp.device_id,
        packet_id=inp.packet_id,
        via=inp.via,
        hop_count=inp.hop_count,
        relay_path=inp.relay_path,
        reported_at=reported_at,
        received_at=now,
        language=inp.language,
        media_ids=inp.media_ids,
        extraction=extraction,
        origin_verified=inp.origin_verified,
        late=inp.late,
        is_demo=inp.is_demo,
    )
    from app.db.types import point_wkt

    report.location = point_wkt(inp.lat, inp.lng)
    db.add(report)
    db.flush()

    # ---- clustering: road reports first try the known closure at that spot
    target: Incident | None = None
    score, factors = 0.0, {}
    closure = _closure_near(db, inp.lat, inp.lng) if inp.type in ROAD_TYPES else None
    if closure and closure.incident_id:
        target = db.get(Incident, closure.incident_id)
        if target and target.status in ("RESOLVED", "CLOSED"):
            target = None
        if target:
            score, factors = (
                1.0,
                {
                    "rule": "same road closure",
                    "closureId": closure.id,
                    "distanceM": round(haversine_m(inp.lat, inp.lng, closure.lat, closure.lng)),
                },
            )
    if target is None:
        decision = find_cluster(db, report, reported_at)
        target, score, factors = decision.incident, decision.score, decision.factors

    created = target is None
    if created:
        seq = next_counter(db, "incident")
        area = area_name(inp.lat, inp.lng)
        target = Incident(
            id=f"INC-{seq:04d}",
            seq=seq,
            type=inp.type,
            title=inp.title or _title_for(inp.type, area, inp.is_sos),
            description=inp.description,
            lat=inp.lat,
            lng=inp.lng,
            location=point_wkt(inp.lat, inp.lng),
            area=area,
            priority="P3",
            suggested_priority="P3",
            status="NEW",
            source=inp.source,
            verification_status="UNVERIFIED",
            people_affected=0,
            injured=0,
            created_at=reported_at,
            updated_at=now,
            last_report_at=reported_at,
            is_demo=inp.is_demo,
        )
        db.add(target)
        db.flush()
    assert target is not None
    report.incident_id = target.id
    report.cluster_score = score
    db.add(
        IncidentCluster(
            id=new_id("CLU"),
            incident_id=target.id,
            report_id=report.id,
            decision="NEW_INCIDENT" if created else "MERGED",
            score=score,
            factors=factors,
            created_at=now,
        )
    )

    # ---- aggregate (reports about the same event describe the same people: take the max, not the sum)
    if TYPE_RANK.get(inp.type, 0) > TYPE_RANK.get(target.type, 0):
        old_type = target.type
        target.type = inp.type
        if not created and not inp.title:
            target.title = _title_for(target.type, target.area, target.is_sos or inp.is_sos)
        if not created:
            add_event(
                db,
                target,
                "NOTE",
                {"message": f"type upgraded {old_type} -> {inp.type} by new report"},
                occurred_at=now,
            )
    target.people_affected = max(target.people_affected, report.people_affected)
    target.injured = max(target.injured, report.injured)
    target.critical_medical = target.critical_medical or report.critical_medical
    target.trapped = target.trapped or report.trapped
    target.vulnerable = target.vulnerable or report.vulnerable
    target.isolated = target.isolated or report.isolated
    if inp.is_sos and not target.is_sos:
        target.is_sos = True
        if not inp.title and not target.title.startswith("SOS"):
            target.title = f"SOS: {target.title}"
    target.last_report_at = max(target.last_report_at, reported_at)
    if not target.description and inp.description:
        target.description = inp.description

    # ---- timeline
    via_data = {
        "reportId": report.id,
        "source": inp.source,
        "via": inp.via,
        "hopCount": inp.hop_count,
        "isSos": inp.is_sos,
    }
    if created:
        add_event(
            db,
            target,
            "REPORTED",
            via_data,
            actor=inp.reporter_label or inp.source.lower(),
            occurred_at=reported_at,
            packet_id=inp.packet_id,
        )
    path = inp.relay_path or []
    for idx, hop in enumerate(path[1:], start=1):
        add_event(
            db,
            target,
            "RELAYED",
            {"reportId": report.id, "hop": idx, "deviceId": hop.get("deviceId"), "transport": hop.get("transport")},
            actor=str(hop.get("deviceId")),
            occurred_at=_parse(hop.get("at")) or now,
            packet_id=inp.packet_id,
        )
    add_event(
        db, target, "RECEIVED", {**via_data, "late": inp.late}, actor="server", occurred_at=now, packet_id=inp.packet_id
    )
    if created:
        add_event(db, target, "INCIDENT_CREATED", {"reportId": report.id, "clusterFactors": factors}, occurred_at=now)
    else:
        add_event(
            db,
            target,
            "REPORT_ADDED",
            {
                "reportId": report.id,
                "clusterScore": score,
                "clusterFactors": factors,
                "reportCount": target.report_count + 1,
            },
            occurred_at=now,
        )

    db.flush()  # the session does not autoflush: make this report visible to the query below
    reports = incident_reports(db, target.id)
    ver = verification_service.recompute(target, reports)
    if ver["becameDisputed"]:
        add_event(db, target, "CONFLICT_DETECTED", {"claims": ver["claims"]}, occurred_at=now)
    if inp.source in ("RESPONDER", "OFFICIAL"):
        add_event(
            db,
            target,
            "VERIFIED",
            {"by": inp.reporter_label or inp.source, "reportId": report.id, "roadClaim": inp.road_claim},
            actor=inp.reporter_label,
            occurred_at=reported_at,
        )

    old_priority, new_priority = retriage(db, target)
    if created or old_priority != new_priority:
        add_event(
            db,
            target,
            "TRIAGED" if created else "PRIORITY_CHANGED",
            {
                "suggestedPriority": new_priority,
                "previous": None if created else old_priority,
                "score": target.priority_score,
                "factors": target.priority_factors,
                "engine": "triage-v1",
            },
            actor="triage engine",
            occurred_at=now,
        )

    # ---- road status evidence -> closures used by every router
    if inp.type in ROAD_TYPES and inp.road_claim:
        if closure is None and target.road_closure_id:
            closure = db.get(RoadClosure, target.road_closure_id)
        if closure is None and inp.road_claim == "BLOCKED":
            road = _nearest_road_name(inp.lat, inp.lng) or "Unnamed road"
            closure = RoadClosure(
                id=new_id("RC"),
                road_name=road,
                lat=inp.lat,
                lng=inp.lng,
                location=point_wkt(inp.lat, inp.lng),
                radius_m=150,
                status="UNCERTAIN",
                reason=f"{TYPE_LABEL.get(inp.type, 'Road issue')} reported ({inp.source.lower()})",
                source=inp.source,
                reported_at=reported_at,
                incident_id=target.id,
                is_demo=inp.is_demo,
            )
            db.add(closure)
        if closure is not None:
            closure.incident_id = closure.incident_id or target.id
            target.road_closure_id = closure.id
            changed = verification_service.apply_to_closure(closure, ver, target.last_verified_at)
            if changed:
                add_event(
                    db,
                    target,
                    "NOTE",
                    {"message": f"road closure {closure.road_name} now {closure.status}", "closureId": closure.id},
                    occurred_at=now,
                )
            queue_event(
                db, "ROAD_CLOSURE_UPDATED", {"id": closure.id, "status": closure.status}, ("command", "responders")
            )

    target.updated_at = now
    target.version += 1
    recompute_status(db, target)
    queue_event(
        db, "INCIDENT_CREATED" if created else "INCIDENT_UPDATED", incident_dict(target), ("command", "responders")
    )
    return IngestResult(report, target, "NEW_INCIDENT" if created else "MERGED", score, factors)


def _parse(value: Any) -> datetime | None:
    from app.core.timeutil import parse_iso

    return parse_iso(value) if isinstance(value, str) else None


# ------------------------------------------------------------------ operator actions
def confirm_priority(db: Session, incident: Incident, priority: str, user: User, reason: str | None) -> None:
    now = utcnow()
    changed = priority != incident.suggested_priority
    incident.priority = priority
    incident.priority_confirmed = True
    incident.priority_confirmed_by = user.name
    incident.priority_confirmed_at = now
    incident.acknowledged_at = incident.acknowledged_at or now
    add_event(
        db,
        incident,
        "PRIORITY_CONFIRMED",
        {"priority": priority, "suggested": incident.suggested_priority, "overridden": changed, "reason": reason},
        user=user,
        occurred_at=now,
    )
    audit(
        db,
        user,
        "incident.priority_confirmed",
        "incident",
        incident.id,
        {"priority": priority, "suggested": incident.suggested_priority, "overridden": changed, "reason": reason},
    )
    touch(db, incident)


def verify_incident(
    db: Session, incident: Incident, user: User, verdict: str, road_status: str | None, note: str | None
) -> None:
    now = utcnow()
    if verdict == "FALSE_REPORT":
        incident.verification_status = "FALSE_REPORT"
        verification_service.recompute(incident, incident_reports(db, incident.id), manual="FALSE_REPORT")
        add_event(
            db, incident, "VERIFICATION_CHANGED", {"verdict": "FALSE_REPORT", "note": note}, user=user, occurred_at=now
        )
        audit(db, user, "incident.marked_false", "incident", incident.id, {"note": note})
        touch(db, incident)
        return
    # Operator verification is recorded as evidence (a RESPONDER-grade report) so the same
    # corroboration / conflict rules apply and the original citizen reports stay untouched.
    ingest_report(
        db,
        ReportInput(
            type=incident.type,
            lat=incident.lat,
            lng=incident.lng,
            description=note or "Verified by command centre",
            source="RESPONDER",
            road_claim=road_status,
            reporter_user_id=user.id,
            reporter_label=f"{user.name} (command centre verification)",
            extract=False,
            is_demo=incident.is_demo,
        ),
        now,
    )
    incident.acknowledged_at = incident.acknowledged_at or now
    audit(db, user, "incident.verified", "incident", incident.id, {"roadStatus": road_status, "note": note})


def resolve_incident(
    db: Session, incident: Incident, user: User | None, note: str | None, actor: str | None = None
) -> None:
    from app.services.resource_service import release_assignment

    now = utcnow()
    for a in db.scalars(select(ResourceAssignment).where(ResourceAssignment.incident_id == incident.id)):
        if a.status not in ("RESOLVED", "DECLINED", "CANCELLED"):
            release_assignment(db, a, "RESOLVED", now)
    incident.status = "RESOLVED"
    incident.resolved_at = now
    add_event(db, incident, "RESOLVED", {"note": note}, user=user, actor=actor, occurred_at=now)
    if user:
        audit(db, user, "incident.resolved", "incident", incident.id, {"note": note})
    touch(db, incident)


def reopen_incident(db: Session, incident: Incident, user: User, note: str | None) -> None:
    incident.status = "NEW"
    incident.resolved_at = None
    add_event(db, incident, "REOPENED", {"note": note}, user=user)
    audit(db, user, "incident.reopened", "incident", incident.id, {"note": note})
    recompute_status(db, incident)
    touch(db, incident)


def touch(db: Session, incident: Incident) -> None:
    incident.updated_at = utcnow()
    incident.version += 1
    queue_event(db, "INCIDENT_UPDATED", incident_dict(incident), ("command", "responders"))


def timeline(db: Session, incident_id: str) -> list[IncidentEvent]:
    return list(
        db.scalars(
            select(IncidentEvent)
            .where(IncidentEvent.incident_id == incident_id)
            .order_by(IncidentEvent.occurred_at, IncidentEvent.recorded_at)
        )
    )


__all__ = [
    "ReportInput",
    "add_event",
    "confirm_priority",
    "ingest_report",
    "iso",
    "recompute_status",
    "reopen_incident",
    "resolve_incident",
    "retriage",
    "timeline",
    "verify_incident",
]
