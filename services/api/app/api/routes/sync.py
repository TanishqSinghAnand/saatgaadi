from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.timeutil import iso, utcnow
from app.db.base import get_db
from app.models import Device, Message, User
from app.schemas.requests import SyncAckIn, SyncPushIn
from app.services import sync_service
from app.services.simulation_service import get_network
from app.services.uow import commit

router = APIRouter(tags=["sync"])


def _touch_device(
    db: Session, device_id: str | None, user: User, stats: dict[str, int] | None, request: Request
) -> None:
    if not device_id:
        return
    dev = db.get(Device, device_id)
    if dev is None or dev.user_id != user.id:
        return
    dev.last_seen_at = utcnow()
    if stats:
        dev.last_stats = {k: int(v) for k, v in stats.items() if isinstance(v, int)}
    dev.is_gateway = request.headers.get("x-gateway") == "1"


@router.post("/sync/push")
def push(
    body: SyncPushIn, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    """Idempotent packet ingestion. Every packet gets its own ACK/REJECT; duplicates are re-acknowledged."""
    results = sync_service.process_packets(db, body.packets, body.device_id, user)
    _touch_device(db, body.device_id, user, body.device_stats, request)
    commit(db)
    return {"results": results, "serverTime": iso(utcnow()), "fieldNetwork": get_network(db)["state"]}


@router.get("/sync/pull")
def pull(
    request: Request,
    cursor: str | None = Query(None, max_length=64),
    device_id: str | None = Query(None, max_length=128, alias="deviceId"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    out = sync_service.pull(db, user, device_id, cursor)
    _touch_device(db, device_id, user, None, request)
    commit(db)
    return out


@router.post("/sync/ack")
def ack(body: SyncAckIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict[str, Any]:
    out = sync_service.ack(db, user, body.device_id, body.cursor, body.alert_ids)
    commit(db)
    return out


@router.get("/sync/status")
def status(
    device_id: str | None = Query(None, max_length=128, alias="deviceId"),
    packet_ids: str | None = Query(None, max_length=8000, alias="packetIds"),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ids = [p for p in (packet_ids or "").split(",") if p][:200]
    return sync_service.status(db, device_id, ids)


@router.get("/relay/messages")
def relay_messages(
    limit: int = Query(50, ge=1, le=200), user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[dict[str, Any]]:
    """Recently received packets with their relay path (for the relay visualisation)."""
    if user.role not in ("COMMAND_CENTER", "ADMIN"):
        return []
    rows = db.scalars(select(Message).order_by(Message.received_at.desc()).limit(limit))
    return [
        {
            "id": m.id,
            "type": m.type,
            "priority": m.priority,
            "status": m.status,
            "sourceDeviceId": m.source_device_id,
            "uploadedBy": m.uploaded_by_device_id,
            "hopCount": m.hop_count,
            "ttl": m.ttl,
            "relayPath": m.relay_path,
            "via": m.via,
            "createdAt": iso(m.created_at),
            "receivedAt": iso(m.received_at),
            "duplicateCount": m.duplicate_count,
            "signatureValid": m.signature_valid,
            "incidentId": m.result_ref.get("incidentId"),
            "simulated": m.is_simulated,
        }
        for m in rows
    ]
