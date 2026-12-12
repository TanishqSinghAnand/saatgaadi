"""Metrics, analytics, audit, simulator controls, demo reset, media upload."""

from __future__ import annotations

import re
from typing import Any

from fastapi import APIRouter, Depends, File, Query, UploadFile
from fastapi.responses import Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import COMMAND, api_error, get_current_user, require_roles
from app.core.config import get_settings
from app.core.timeutil import iso, new_id, utcnow
from app.db.base import get_db
from app.models import AuditLog, Media, User
from app.schemas.requests import NetworkIn, SimStartIn, VirtualDeviceIn
from app.services import metrics_service, seed, simulation_service
from app.services.audit import audit
from app.services.realtime import hub
from app.services.storage import get_storage
from app.services.uow import commit, queue_event

router = APIRouter()


def _demo_enabled() -> None:
    if not get_settings().demo_mode:
        raise api_error(403, "DEMO_DISABLED", "simulation / demo endpoints are disabled (DEMO_MODE=false)")


# ------------------------------------------------------------------ metrics + analytics + audit
@router.get("/metrics", tags=["metrics"])
def metrics(_: User = Depends(require_roles(*COMMAND)), db: Session = Depends(get_db)) -> dict[str, Any]:
    out = metrics_service.compute(db)
    out["realtime"] = hub.stats
    return out


@router.get("/analytics", tags=["metrics"])
def analytics(
    hours: int = Query(6, ge=1, le=72), _: User = Depends(require_roles(*COMMAND)), db: Session = Depends(get_db)
) -> dict[str, Any]:
    return metrics_service.charts(db, hours=hours)


@router.get("/recovery", tags=["metrics"])
def recovery(_: User = Depends(require_roles(*COMMAND)), db: Session = Depends(get_db)) -> dict[str, Any]:
    from app.models import Incident, MissingPerson, Need, RoadClosure, Shelter

    incidents = list(db.scalars(select(Incident)))
    needs = list(db.scalars(select(Need)))
    return {
        "damageReports": sum(1 for i in incidents if i.type in ("INFRASTRUCTURE_DAMAGE", "BUILDING_COLLAPSE")),
        "unresolvedCases": sum(1 for i in incidents if i.status not in ("RESOLVED", "CLOSED")),
        "resolvedCases": sum(1 for i in incidents if i.status == "RESOLVED"),
        "reliefDelivered": [
            {"type": n.type, "delivered": n.fulfilled_quantity, "required": n.quantity, "unit": n.unit, "area": n.area}
            for n in needs
            if n.fulfilled_quantity > 0
        ],
        "openNeeds": sum(1 for n in needs if n.status in ("OPEN", "PARTIAL")),
        "missingPersons": {
            "open": db.scalar(select(func.count()).select_from(MissingPerson).where(MissingPerson.status != "RESOLVED"))
            or 0
        },
        "infrastructure": [
            {"road": c.road_name, "status": c.status, "reason": c.reason} for c in db.scalars(select(RoadClosure))
        ],
        "shelters": [
            {"id": s.id, "name": s.name, "occupancy": s.current_occupancy, "capacity": s.capacity, "status": s.status}
            for s in db.scalars(select(Shelter))
        ],
    }


@router.get("/audit", tags=["audit"])
def audit_log(
    limit: int = Query(100, ge=1, le=500), _: User = Depends(require_roles(*COMMAND)), db: Session = Depends(get_db)
) -> list[dict[str, Any]]:
    rows = db.scalars(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit))
    return [
        {
            "id": a.id,
            "at": iso(a.created_at),
            "actor": a.actor_label,
            "action": a.action,
            "entityType": a.entity_type,
            "entityId": a.entity_id,
            "details": a.details,
        }
        for a in rows
    ]


# ------------------------------------------------------------------ simulator (DEMO)
@router.get("/simulation/state", tags=["simulation"])
def sim_state(_: User = Depends(require_roles(*COMMAND)), db: Session = Depends(get_db)) -> dict[str, Any]:
    return simulation_service.state_view(db)


@router.post("/simulation/network", tags=["simulation"])
def sim_network(
    body: NetworkIn, user: User = Depends(require_roles(*COMMAND)), db: Session = Depends(get_db)
) -> dict[str, Any]:
    _demo_enabled()
    out = simulation_service.set_network(db, body.state, body.gateway_available, user)
    commit(db)
    return out


@router.post("/simulation/advance", tags=["simulation"])
def sim_advance(user: User = Depends(require_roles(*COMMAND)), db: Session = Depends(get_db)) -> dict[str, Any]:
    _demo_enabled()
    out = simulation_service.advance(db, user)
    commit(db)
    return out


@router.post("/simulation/tick", tags=["simulation"])
def sim_tick(user: User = Depends(require_roles(*COMMAND)), db: Session = Depends(get_db)) -> dict[str, Any]:
    _demo_enabled()
    out = simulation_service.mesh_tick(db, simulation_service.get_state(db))
    commit(db)
    return out


@router.post("/simulation/start", tags=["simulation"])
def sim_start(
    body: SimStartIn, user: User = Depends(require_roles(*COMMAND)), db: Session = Depends(get_db)
) -> dict[str, Any]:
    _demo_enabled()
    out = simulation_service.start(db, user, body.load, body.network)
    commit(db)
    return out


@router.post("/simulation/stop", tags=["simulation"])
def sim_stop(user: User = Depends(require_roles(*COMMAND)), db: Session = Depends(get_db)) -> dict[str, Any]:
    out = simulation_service.stop(db, user)
    commit(db)
    return out


@router.post("/simulation/devices", status_code=201, tags=["simulation"])
def sim_device(
    body: VirtualDeviceIn, user: User = Depends(require_roles(*COMMAND)), db: Session = Depends(get_db)
) -> dict[str, Any]:
    _demo_enabled()
    dev = simulation_service.add_virtual_device(db, body.lat, body.lng, body.gateway, body.label)
    audit(db, user, "simulation.device_added", "simulation", dev["id"], {"gateway": body.gateway})
    commit(db)
    return dev


@router.post("/demo/reset", tags=["simulation"])
def demo_reset(user: User = Depends(require_roles(*COMMAND)), db: Session = Depends(get_db)) -> dict[str, Any]:
    _demo_enabled()
    summary = seed.reset_demo(db, user)
    queue_event(db, "DEMO_RESET", summary, ("command", "responders"))
    commit(db)
    return summary


# ------------------------------------------------------------------ media (images / audio)
ALLOWED = {
    "image/jpeg": ("image", (".jpg", ".jpeg")),
    "image/png": ("image", (".png",)),
    "image/webp": ("image", (".webp",)),
    "audio/mp4": ("audio", (".m4a", ".mp4")),
    "audio/aac": ("audio", (".aac",)),
    "audio/mpeg": ("audio", (".mp3",)),
    "audio/ogg": ("audio", (".ogg", ".opus")),
}
MAGIC = {"image/jpeg": b"\xff\xd8\xff", "image/png": b"\x89PNG", "image/webp": b"RIFF"}


@router.post("/media", status_code=201, tags=["media"])
async def upload_media(
    file: UploadFile = File(...),
    report_id: str | None = Query(None, max_length=128, alias="reportId"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    mime = (file.content_type or "").lower()
    if mime not in ALLOWED:
        raise api_error(415, "UNSUPPORTED_MEDIA", f"type {mime or 'unknown'} not allowed")
    kind, exts = ALLOWED[mime]
    name = (file.filename or "").lower()
    if not any(name.endswith(e) for e in exts):
        raise api_error(415, "BAD_EXTENSION", "file extension does not match its type")
    limit = get_settings().max_upload_mb * 1024 * 1024
    data = await file.read(limit + 1)
    if len(data) > limit:
        raise api_error(413, "TOO_LARGE", f"max {get_settings().max_upload_mb} MB")
    if mime in MAGIC and not data.startswith(MAGIC[mime]):
        raise api_error(415, "BAD_CONTENT", "file content does not match its type")
    media_id = new_id("MED")
    key = f"{kind}/{media_id}{exts[0]}"  # server-generated key: no user-controlled paths
    try:
        get_storage().put(key, data, mime)
    except Exception as exc:
        raise api_error(
            503, "STORAGE_UNAVAILABLE", "media storage unavailable - keep the file queued and retry later"
        ) from exc
    db.add(
        Media(
            id=media_id,
            owner_user_id=user.id,
            kind=kind,
            mime=mime,
            size=len(data),
            storage_key=key,
            report_id=report_id,
            created_at=utcnow(),
        )
    )
    commit(db)
    return {"id": media_id, "kind": kind, "size": len(data)}


@router.get("/media/{media_id}", tags=["media"])
def get_media(media_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> Response:
    if not re.fullmatch(r"MED-[0-9a-f]{12}", media_id):
        raise api_error(404, "NOT_FOUND", "media not found")
    m = db.get(Media, media_id)
    if m is None or (user.role == "CITIZEN" and m.owner_user_id != user.id):
        raise api_error(404, "NOT_FOUND", "media not found")
    return Response(content=get_storage().get(m.storage_key), media_type=m.mime)
