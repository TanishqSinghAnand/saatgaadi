from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import COMMAND, FIELD_STAFF, api_error, get_current_user, require_roles
from app.core.timeutil import parse_iso, utcnow
from app.db.base import get_db
from app.models import Incident, IncidentCluster, Resource, ResourceAssignment, User
from app.schemas.requests import (
    AssignIn,
    ConfirmPriorityIn,
    ExtractIn,
    IncidentCreateIn,
    IncidentPatchIn,
    IncidentStatusIn,
    TranslateIn,
    VerifyIn,
)
from app.services import incident_service, metrics_service, resource_service
from app.services.ai_service import get_ai
from app.services.audit import audit
from app.services.incident_service import ReportInput, ingest_report
from app.services.serializers import assignment_dict, event_dict, incident_dict, report_dict
from app.services.uow import commit

router = APIRouter(tags=["incidents"])
OPEN = ("NEW", "TRIAGED", "ASSIGNED", "EN_ROUTE", "ON_SCENE")
PUBLIC_FIELDS = (
    "id",
    "type",
    "title",
    "priority",
    "status",
    "badge",
    "verificationStatus",
    "confidenceLevel",
    "area",
    "updatedAt",
    "inHazardZone",
    "stale",
)


def _get(db: Session, incident_id: str) -> Incident:
    inc = db.get(Incident, incident_id)
    if inc is None:
        raise api_error(404, "NOT_FOUND", f"incident {incident_id} not found")
    return inc


def _assignments(db: Session, incident_id: str) -> list[dict[str, Any]]:
    return [
        assignment_dict(a, db.get(Resource, a.resource_id))
        for a in db.scalars(select(ResourceAssignment).where(ResourceAssignment.incident_id == incident_id))
    ]


def _public(i: Incident) -> dict[str, Any]:
    d = incident_dict(i)
    return {k: d[k] for k in PUBLIC_FIELDS} | {"lat": round(i.lat, 3), "lng": round(i.lng, 3)}


@router.get("/incidents")
def list_incidents(
    status: str = Query("open", pattern="^(open|all|resolved)$"),
    priority: str | None = Query(None, pattern="^P[1-3]$"),
    type: str | None = Query(None, max_length=32),
    verification: str | None = Query(None, max_length=24),
    area: str | None = Query(None, max_length=80),
    since: str | None = Query(None, max_length=40),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    q = select(Incident)
    if status == "open":
        q = q.where(Incident.status.in_(OPEN))
    elif status == "resolved":
        q = q.where(Incident.status.in_(("RESOLVED", "CLOSED")))
    if priority:
        q = q.where(Incident.priority == priority)
    if type:
        q = q.where(Incident.type == type)
    if verification:
        q = q.where(Incident.verification_status == verification)
    if area:
        q = q.where(Incident.area == area)
    if since and (ts := parse_iso(since)):
        q = q.where(Incident.updated_at > ts)
    total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
    rows = list(
        db.scalars(
            q.order_by(Incident.priority, Incident.priority_score.desc(), Incident.updated_at.desc())
            .limit(limit)
            .offset(offset)
        )
    )
    if user.role == "CITIZEN":
        items = [_public(i) for i in rows]
    else:
        by_inc: dict[str, list[dict[str, Any]]] = {}
        ids = [i.id for i in rows]
        if ids:
            for a in db.scalars(select(ResourceAssignment).where(ResourceAssignment.incident_id.in_(ids))):
                by_inc.setdefault(a.incident_id, []).append(assignment_dict(a, db.get(Resource, a.resource_id)))
        items = [incident_dict(i, by_inc.get(i.id, [])) for i in rows]
    return {"items": items, "total": total, "limit": limit, "offset": offset, "serverTime": utcnow().isoformat()}


@router.post("/incidents", status_code=201)
def create_incident(
    body: IncidentCreateIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    """Direct (online) report. Offline-capable clients send the same data as a packet via /sync/push."""
    source = {"CITIZEN": "CITIZEN", "RESPONDER": "RESPONDER"}.get(user.role, "OFFICIAL")
    rid = f"R-{body.client_id}" if body.client_id else None
    if rid:
        from app.models import IncidentReport

        existing = db.get(IncidentReport, rid)
        if existing is not None:  # idempotent retry
            inc = db.get(Incident, existing.incident_id) if existing.incident_id else None
            return {
                "incident": incident_dict(inc) if inc else None,
                "report": report_dict(existing),
                "decision": "DUPLICATE",
            }
    res = ingest_report(
        db,
        ReportInput(
            id=rid,
            type=body.type,
            lat=body.lat,
            lng=body.lng,
            description=body.description,
            is_sos=body.is_sos,
            source=source,
            severity=body.severity,
            people_affected=body.people_affected,
            injured=body.injured,
            critical_medical=body.critical_medical,
            vulnerable=body.vulnerable,
            road_claim=body.road_status,
            reporter_user_id=user.id,
            reporter_label=user.name,
            responder_id=user.responder_id,
        ),
    )
    audit(db, user, "incident.report", "incident", res.incident.id, {"decision": res.decision, "type": body.type})
    commit(db)
    inc = res.incident
    return {
        "incident": incident_dict(inc) if user.role != "CITIZEN" else _public(inc),
        "report": report_dict(res.report),
        "decision": res.decision,
        "clusterScore": res.score,
    }


@router.get("/incidents/{incident_id}")
def get_incident(
    incident_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    inc = _get(db, incident_id)
    reports = incident_service.incident_reports(db, inc.id)
    if user.role == "CITIZEN":
        own = [r for r in reports if r.reporter_user_id == user.id]
        return {"incident": _public(inc), "myReports": [report_dict(r) for r in own]}
    clusters = list(db.scalars(select(IncidentCluster).where(IncidentCluster.incident_id == inc.id)))
    restricted = user.role not in COMMAND
    return {
        "incident": incident_dict(inc, _assignments(db, inc.id)),
        "reports": [report_dict(r, restricted=restricted) for r in reports],
        "timeline": [event_dict(e) for e in incident_service.timeline(db, inc.id)],
        "clusterDecisions": [
            {"reportId": c.report_id, "decision": c.decision, "score": c.score, "factors": c.factors} for c in clusters
        ],
    }


@router.get("/incidents/{incident_id}/timeline")
def get_timeline(
    incident_id: str, _: User = Depends(require_roles(*FIELD_STAFF)), db: Session = Depends(get_db)
) -> list[dict[str, Any]]:
    _get(db, incident_id)
    return [event_dict(e) for e in incident_service.timeline(db, incident_id)]


@router.patch("/incidents/{incident_id}")
def patch_incident(
    incident_id: str,
    body: IncidentPatchIn,
    user: User = Depends(require_roles(*COMMAND)),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    inc = _get(db, incident_id)
    if body.base_version is not None and body.base_version != inc.version:
        raise api_error(409, "VERSION_CONFLICT", f"incident changed (server version {inc.version}); reload and retry")
    changes = body.model_dump(exclude_none=True, exclude={"base_version"})
    for k, v in changes.items():
        setattr(inc, {"people_affected": "people_affected", "injured": "injured"}.get(k, k), v)
    if {"type", "people_affected", "injured"} & changes.keys():
        incident_service.retriage(db, inc)
    incident_service.add_event(db, inc, "NOTE", {"message": "incident edited", "fields": sorted(changes)}, user=user)
    audit(db, user, "incident.updated", "incident", inc.id, {"fields": sorted(changes)})
    incident_service.touch(db, inc)
    commit(db)
    return incident_dict(inc, _assignments(db, inc.id))


@router.post("/incidents/{incident_id}/confirm-priority")
def confirm_priority(
    incident_id: str,
    body: ConfirmPriorityIn,
    user: User = Depends(require_roles(*COMMAND)),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    inc = _get(db, incident_id)
    incident_service.confirm_priority(db, inc, body.priority, user, body.reason)
    incident_service.recompute_status(db, inc)
    commit(db)
    return incident_dict(inc, _assignments(db, inc.id))


@router.post("/incidents/{incident_id}/verify")
def verify(
    incident_id: str, body: VerifyIn, user: User = Depends(require_roles(*FIELD_STAFF)), db: Session = Depends(get_db)
) -> dict[str, Any]:
    inc = _get(db, incident_id)
    incident_service.verify_incident(db, inc, user, body.verdict, body.road_status, body.note)
    commit(db)
    return incident_dict(inc, _assignments(db, inc.id))


@router.get("/incidents/{incident_id}/recommendations")
def recommendations(
    incident_id: str, _: User = Depends(require_roles(*COMMAND)), db: Session = Depends(get_db)
) -> dict[str, Any]:
    return resource_service.recommend(db, _get(db, incident_id))


@router.post("/incidents/{incident_id}/assign")
def assign(
    incident_id: str, body: AssignIn, user: User = Depends(require_roles(*COMMAND)), db: Session = Depends(get_db)
) -> dict[str, Any]:
    inc = _get(db, incident_id)
    if inc.status in ("RESOLVED", "CLOSED"):
        raise api_error(409, "INCIDENT_CLOSED", "incident is resolved")
    recs = resource_service.recommend(db, inc) if body.recommended else {"needs": []}
    cand = {c["resource"]["id"]: c for n in recs["needs"] for c in n["candidates"]}
    created = []
    for rid in body.resource_ids:
        res = db.get(Resource, rid)
        if res is None:
            raise api_error(404, "NOT_FOUND", f"resource {rid} not found")
        try:
            a = resource_service.create_assignment(db, inc, res, user, rid in cand, cand.get(rid))
        except ValueError as exc:
            raise api_error(409, "RESOURCE_UNAVAILABLE", str(exc)) from exc
        created.append(assignment_dict(a, res))
    commit(db)
    return {"incident": incident_dict(inc, _assignments(db, inc.id)), "assignments": created}


@router.post("/incidents/{incident_id}/status")
def set_status(
    incident_id: str,
    body: IncidentStatusIn,
    user: User = Depends(require_roles(*COMMAND)),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    inc = _get(db, incident_id)
    if body.status == "RESOLVED":
        incident_service.resolve_incident(db, inc, user, body.note)
    else:
        incident_service.reopen_incident(db, inc, user, body.note)
    commit(db)
    return incident_dict(inc, _assignments(db, inc.id))


# ------------------------------------------------------------------ AI decision support
@router.get("/ai/status")
def ai_status(_: User = Depends(get_current_user)) -> dict[str, Any]:
    return get_ai().status


@router.post("/ai/extract")
def ai_extract(body: ExtractIn, _: User = Depends(get_current_user)) -> dict[str, Any]:
    return {
        "suggestion": get_ai().extract(body.text, is_sos=body.is_sos),
        "label": "AI SUGGESTION - confirm before acting",
    }


@router.post("/ai/translate")
def ai_translate(body: TranslateIn, _: User = Depends(get_current_user)) -> dict[str, Any]:
    return get_ai().translate(body.text, body.target)


@router.get("/ai/summary")
def ai_summary(_: User = Depends(require_roles(*COMMAND)), db: Session = Depends(get_db)) -> dict[str, Any]:
    return get_ai().summarize(metrics_service.situation_facts(db))
