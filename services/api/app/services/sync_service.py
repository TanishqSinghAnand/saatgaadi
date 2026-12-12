"""Sync + relay ingestion (server side of the store-and-forward protocol).

push  : idempotent packet ingestion - every packet gets its own result
        (ACCEPTED | ACCEPTED_LATE | DUPLICATE | REJECTED | EXPIRED); a duplicate is
        acknowledged again so relays stop retrying, and its extra relay path is kept.
pull  : downstream changes since a cursor (alerts, shelters, hazards, closures,
        incidents, missions, family, and the fate of the caller's own packets).
ack   : device confirms it received a pull cursor.
status: server/network state + delivery status lookup for packet ids.

Conflict strategy: append-only evidence (reports, check-ins, status history), forward-only
mission lifecycle, latest-valid-version for mutable records, server timestamp authority.
"""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

from pydantic import BaseModel, Field, ValidationError, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.canonical import compute_checksum, verify_signature
from app.core.logging import log_event
from app.core.timeutil import iso, new_id, parse_iso, utcnow
from app.models import (
    Alert,
    Device,
    Hazard,
    Incident,
    IncidentReport,
    Message,
    MessageRelay,
    MissingPerson,
    Need,
    Resource,
    ResourceAssignment,
    Responder,
    RoadClosure,
    Shelter,
    SyncEvent,
    User,
)
from app.services import field_service
from app.services.incident_service import ReportInput, ingest_report
from app.services.resource_service import update_assignment_status
from app.services.serializers import (
    alert_dict,
    assignment_dict,
    closure_dict,
    hazard_dict,
    incident_dict,
    resource_dict,
    shelter_dict,
)
from app.services.uow import queue_event

log = logging.getLogger("disasteros.sync")

PACKET_TYPES = {
    "SOS",
    "INCIDENT_REPORT",
    "RESPONDER_STATUS",
    "SHELTER_CHECKIN",
    "RESOURCE_UPDATE",
    "MISSING_PERSON",
    "SIGHTING",
    "SAFETY_CHECKIN",
    "NEED_REPORT",
    "MESSAGE",
    "ALERT",
    "ACK",
}
SOS_TO_TYPE = {
    "MEDICAL": "MEDICAL_EMERGENCY",
    "FIRE": "FIRE",
    "FLOOD": "FLOOD",
    "TRAPPED": "PERSON_TRAPPED",
    "BUILDING_COLLAPSE": "BUILDING_COLLAPSE",
    "LANDSLIDE": "LANDSLIDE",
    "OTHER": "OTHER",
}
INCIDENT_TYPES = {
    "FLOOD", "FLOODED_ROAD", "FIRE", "ROAD_BLOCKAGE", "BUILDING_COLLAPSE", "PERSON_TRAPPED", "MEDICAL_EMERGENCY",
    "LANDSLIDE", "MISSING_PERSON", "INFRASTRUCTURE_DAMAGE", "POWER_OUTAGE", "WATER_SHORTAGE", "FOOD_SHORTAGE", "OTHER",
}  # fmt: skip
MAX_AGE = timedelta(days=7)
MAX_TEXT = 2000


class RelayHopIn(BaseModel):
    deviceId: str = Field(min_length=1, max_length=128)
    at: str
    transport: str


class PacketIn(BaseModel):
    """Structural validation of one packet (the checksum is verified separately)."""

    protocol: int
    id: str = Field(pattern=r"^[A-Z]{2,4}-[A-Za-z0-9_.:-]{4,96}$")
    type: str
    sourceDeviceId: str = Field(min_length=1, max_length=128)
    sourceUserId: str | None = Field(default=None, max_length=64)
    createdAt: str
    updatedAt: str
    expiresAt: str
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    priority: str = Field(pattern=r"^P[0-4]$")
    version: int = Field(ge=1, le=1_000_000)
    payload: dict[str, Any]
    checksum: str = Field(pattern=r"^[0-9a-f]{64}$")
    signature: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    ttl: int = Field(ge=0, le=16)
    hopCount: int = Field(ge=0, le=32)
    relayPath: list[RelayHopIn] = Field(min_length=1, max_length=32)
    lastKnownStatus: str

    @field_validator("type")
    @classmethod
    def _type(cls, v: str) -> str:
        if v not in PACKET_TYPES:
            raise ValueError("unknown packet type")
        return v

    @field_validator("protocol")
    @classmethod
    def _protocol(cls, v: int) -> int:
        if v != 1:
            raise ValueError("unsupported protocol version")
        return v


class RejectError(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def _result(
    packet_id: str, status: str, reason: str | None = None, ref: dict[str, Any] | None = None
) -> dict[str, Any]:
    return {
        "packetId": packet_id,
        "status": status,
        "reason": reason,
        "incidentId": (ref or {}).get("incidentId"),
        "reportId": (ref or {}).get("reportId"),
        "ackedAt": iso(utcnow()),
    }


def _num(payload: dict[str, Any], key: str, lo: int = 0, hi: int = 10000) -> int | None:
    v = payload.get(key)
    if v is None:
        return None
    try:
        return max(lo, min(hi, int(v)))
    except (TypeError, ValueError):
        return None


def _text(payload: dict[str, Any], key: str) -> str | None:
    v = payload.get(key)
    return str(v)[:MAX_TEXT] if isinstance(v, str) and v.strip() else None


def process_packets(
    db: Session,
    raw_packets: list[dict[str, Any]],
    uploader_device_id: str | None,
    uploader_user: User | None,
    simulated: bool = False,
) -> list[dict[str, Any]]:
    results = []
    counts = {"accepted": 0, "duplicates": 0, "rejected": 0}
    for raw in raw_packets:
        pid = str(raw.get("id") if isinstance(raw, dict) else "unknown")[:128]
        savepoint = db.begin_nested()
        try:
            r = _process_one(db, raw, uploader_device_id, uploader_user, simulated)
            savepoint.commit()
        except RejectError as exc:
            savepoint.rollback()
            r = _result(pid, "REJECTED", exc.code)
            log_event(log, "packet rejected", logging.WARNING, packet=pid, reason=exc.code)
        except Exception as exc:
            savepoint.rollback()
            r = _result(pid, "REJECTED", "PROCESSING_ERROR")
            log.exception("packet processing failed", extra={"fields": {"packet": pid, "error": type(exc).__name__}})
        if r["status"] in ("ACCEPTED", "ACCEPTED_LATE"):
            counts["accepted"] += 1
        elif r["status"] == "DUPLICATE":
            counts["duplicates"] += 1
        else:
            counts["rejected"] += 1
        results.append(r)
    db.add(
        SyncEvent(
            id=new_id("SYN"),
            device_id=uploader_device_id,
            user_id=uploader_user.id if uploader_user else None,
            kind="PUSH",
            packets=len(raw_packets),
            accepted=counts["accepted"],
            duplicates=counts["duplicates"],
            rejected=counts["rejected"],
            detail={"simulated": simulated},
            created_at=utcnow(),
        )
    )
    log_event(log, "sync push", device=uploader_device_id, packets=len(raw_packets), **counts)
    queue_event(
        db,
        "SYNC_COMPLETED",
        {"deviceId": uploader_device_id, "packets": len(raw_packets), **counts, "simulated": simulated},
    )
    return results


def _process_one(
    db: Session, raw: Any, uploader_device_id: str | None, uploader_user: User | None, simulated: bool
) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise RejectError("INVALID_SCHEMA")
    try:
        p = PacketIn.model_validate(raw)
    except ValidationError as exc:
        raise RejectError("INVALID_SCHEMA") from exc
    if compute_checksum(raw) != p.checksum:
        raise RejectError("INVALID_CHECKSUM")
    now = utcnow()
    created = parse_iso(p.createdAt)
    expires = parse_iso(p.expiresAt)
    if created is None or expires is None:
        raise RejectError("INVALID_SCHEMA")

    existing = db.get(Message, p.id)
    if existing is not None:
        existing.duplicate_count += 1
        known = {h["deviceId"] for h in existing.relay_path}
        extra = [h.model_dump() for h in p.relayPath if h.deviceId not in known]
        if extra:
            existing.relay_path = [*existing.relay_path, *extra]
        return _result(p.id, "DUPLICATE", None, existing.result_ref)

    if now - created > MAX_AGE:
        return _result(p.id, "EXPIRED", "older than 7 days")
    late = now > expires  # evidence is never discarded: late packets are accepted and flagged

    device = db.get(Device, p.sourceDeviceId)
    signature_valid: bool | None = None
    if device is not None and p.signature:
        signature_valid = verify_signature(device.packet_key, p.checksum, p.signature)
        if signature_valid is False:
            raise RejectError("INVALID_SIGNATURE")
    origin_user_id = device.user_id if (device is not None and signature_valid) else None
    uploader_is_origin = (
        uploader_user is not None and p.sourceUserId == uploader_user.id and uploader_device_id == p.sourceDeviceId
    )
    authenticated_user_id = origin_user_id or (uploader_user.id if uploader_is_origin and uploader_user else None)

    via = "INTERNET" if p.hopCount == 0 else ("SIMULATED_MESH" if simulated else "NEARBY")
    ref = _dispatch(db, p, raw, via, late, authenticated_user_id, signature_valid, created, uploader_user)

    msg = Message(
        id=p.id,
        type=p.type,
        priority=p.priority,
        source_device_id=p.sourceDeviceId,
        source_user_id=p.sourceUserId,
        uploaded_by_device_id=uploader_device_id,
        uploaded_by_user_id=uploader_user.id if uploader_user else None,
        created_at=created,
        received_at=now,
        hop_count=p.hopCount,
        ttl=p.ttl,
        relay_path=[h.model_dump() for h in p.relayPath],
        via=via,
        checksum=p.checksum,
        signature_valid=signature_valid,
        payload=p.payload,
        latitude=p.latitude,
        longitude=p.longitude,
        status="ACCEPTED_LATE" if late else "ACCEPTED",
        result_ref=ref,
        is_simulated=simulated,
    )
    db.add(msg)
    db.flush()
    for idx, hop in enumerate(p.relayPath):
        db.add(
            MessageRelay(
                id=new_id("HOP"),
                message_id=p.id,
                hop_index=idx,
                device_id=hop.deviceId,
                transport=hop.transport,
                at=parse_iso(hop.at) or now,
            )
        )
    return _result(p.id, "ACCEPTED_LATE" if late else "ACCEPTED", "late delivery" if late else None, ref)


def _dispatch(
    db: Session,
    p: PacketIn,
    raw: dict[str, Any],
    via: str,
    late: bool,
    auth_user_id: str | None,
    signature_valid: bool | None,
    created: Any,
    uploader_user: User | None,
) -> dict[str, Any]:
    pl = p.payload
    lat, lng = p.latitude, p.longitude
    common = {
        "device_id": p.sourceDeviceId,
        "packet_id": p.id,
        "via": via,
        "hop_count": p.hopCount,
        "relay_path": [h.model_dump() for h in p.relayPath],
        "reported_at": created,
        "reporter_user_id": p.sourceUserId,
        "origin_verified": bool(signature_valid) or auth_user_id is not None,
        "late": late,
        "is_demo": bool(pl.get("demo")),
    }
    if p.type in ("SOS", "INCIDENT_REPORT"):
        if lat is None or lng is None:
            raise RejectError("LOCATION_REQUIRED")
        if p.type == "SOS":
            itype = SOS_TO_TYPE.get(str(pl.get("emergencyType", "OTHER")), "OTHER")
        else:
            itype = str(pl.get("type", "OTHER"))
            if itype not in INCIDENT_TYPES:
                raise RejectError("INVALID_INCIDENT_TYPE")
        reporter = db.get(User, auth_user_id) if auth_user_id else None
        source = (
            "RESPONDER"
            if reporter is not None and reporter.role == "RESPONDER" and p.type == "INCIDENT_REPORT"
            else "CITIZEN"
        )
        road_claim = pl.get("roadStatus") if pl.get("roadStatus") in ("BLOCKED", "OPEN") else None
        res = ingest_report(
            db,
            ReportInput(
                type=itype,
                lat=lat,
                lng=lng,
                description=_text(pl, "description"),
                is_sos=p.type == "SOS",
                source=source,
                severity=_num(pl, "severity", 1, 5),
                people_affected=_num(pl, "people", 0, 5000),
                injured=_num(pl, "injured", 0, 5000),
                critical_medical=bool(pl.get("critical")),
                trapped=bool(pl.get("trapped")) or itype == "PERSON_TRAPPED",
                vulnerable=bool(pl.get("vulnerable")),
                road_claim=road_claim,
                reporter_label=(
                    reporter.name
                    if reporter
                    else (str(pl.get("reporterLabel"))[:120] if pl.get("reporterLabel") else None)
                ),
                responder_id=reporter.responder_id if reporter else None,
                media_ids=[str(m)[:64] for m in (pl.get("mediaIds") or [])][:5],
                id=f"R-{p.id}",
                **common,
            ),
        )
        return {"incidentId": res.incident.id, "reportId": res.report.id, "decision": res.decision}

    if p.type == "RESPONDER_STATUS":
        a = db.get(ResourceAssignment, str(pl.get("assignmentId", "")))
        if a is None:
            raise RejectError("UNKNOWN_ASSIGNMENT")
        rsp = db.get(Responder, a.responder_id) if a.responder_id else None
        # Mission updates must be attributable: signed by the responder's device or uploaded by them.
        if rsp is None or rsp.user_id is None or rsp.user_id != auth_user_id:
            raise RejectError("UNAUTHENTICATED_ORIGIN")
        status = str(pl.get("status", ""))
        out = update_assignment_status(
            db,
            a,
            status,
            actor=rsp.callsign,
            user=db.get(User, rsp.user_id),
            reported_at=created,
            packet_id=p.id,
            lat=lat,
            lng=lng,
            note=_text(pl, "note"),
        )
        return {"incidentId": a.incident_id, "assignmentId": a.id, "applied": out["applied"], "reason": out["reason"]}

    if p.type == "SHELTER_CHECKIN":
        shelter = db.get(Shelter, str(pl.get("shelterId", "")))
        if shelter is None:
            raise RejectError("UNKNOWN_SHELTER")
        out = field_service.shelter_checkin(
            db,
            shelter,
            _num(pl, "people", 1, 500) or 1,
            str(pl.get("direction", "IN")),
            auth_user_id,
            packet_id=p.id,
            at=created,
        )
        return {"shelterId": shelter.id, "warning": out["warning"]}

    if p.type == "RESOURCE_UPDATE":
        resource = db.get(Resource, str(pl.get("resourceId", "")))
        if resource is None:
            raise RejectError("UNKNOWN_RESOURCE")
        user = db.get(User, auth_user_id) if auth_user_id else None
        if user is None or user.role not in ("RESPONDER", "COMMAND_CENTER", "ADMIN"):
            raise RejectError("UNAUTHENTICATED_ORIGIN")
        return apply_resource_update(db, resource, pl, created, user)

    if p.type == "NEED_REPORT":
        if lat is None or lng is None:
            raise RejectError("LOCATION_REQUIRED")
        if pl.get("type") not in (
            "WATER",
            "FOOD",
            "MEDICINE",
            "BABY_SUPPLIES",
            "BLOOD",
            "POWER",
            "SHELTER",
            "MEDICAL_ASSISTANCE",
            "OTHER",
        ):
            raise RejectError("INVALID_NEED_TYPE")
        n = field_service.create_need(db, {**pl, "lat": lat, "lng": lng}, auth_user_id, packet_id=p.id)
        return {"needId": n.id}

    if p.type == "SAFETY_CHECKIN":
        user = db.get(User, auth_user_id) if auth_user_id else None
        if user is None:
            raise RejectError("UNAUTHENTICATED_ORIGIN")
        s = field_service.safety_checkin(
            db, user, str(pl.get("status", "SAFE")), lat, lng, _text(pl, "note"), packet_id=p.id, at=created
        )
        return {"checkinId": s.id}

    if p.type == "MISSING_PERSON":
        if not pl.get("name"):
            raise RejectError("NAME_REQUIRED")
        m = field_service.create_missing_person(
            db, {**pl, "lastKnownLat": lat, "lastKnownLng": lng}, p.sourceUserId, mp_id=f"MP-{p.id}"
        )
        return {"missingPersonId": m.id}

    if p.type == "SIGHTING":
        mp = db.get(MissingPerson, str(pl.get("missingPersonId", "")))
        if mp is None:
            raise RejectError("UNKNOWN_MISSING_PERSON")
        sighting = field_service.add_sighting(
            db, mp, {**pl, "lat": lat, "lng": lng}, p.sourceUserId, sighting_id=f"S-{p.id}"
        )
        return {"sightingId": sighting.id}

    if p.type == "ALERT":
        raise RejectError("ALERTS_ARE_SERVER_ISSUED")
    return {}  # MESSAGE / ACK: stored in the message log only


def apply_resource_update(db: Session, res: Resource, pl: dict[str, Any], client_ts: Any, user: User) -> dict[str, Any]:
    """Latest-valid-version for mutable records, with conflicts recorded (never silently lost)."""
    base_version = pl.get("baseVersion")
    conflict = isinstance(base_version, int) and base_version < res.version
    changes: dict[str, Any] = {}
    if pl.get("status") in ("AVAILABLE", "RESERVED", "UNAVAILABLE") and res.current_assignment_id is None:
        changes["status"] = pl["status"]
    if isinstance(pl.get("quantity"), (int, float)) and pl["quantity"] >= 0:
        changes["quantity"] = float(pl["quantity"])
    if isinstance(pl.get("note"), str):
        changes["note"] = pl["note"][:300]
    applied = not conflict or client_ts >= res.updated_at
    if applied:
        for k, v in changes.items():
            setattr(res, k, v)
        res.version += 1
        res.updated_at = utcnow()
        queue_event(db, "RESOURCE_STATUS_UPDATED", resource_dict(res))
    db.add(
        SyncEvent(
            id=new_id("SYN"),
            user_id=user.id,
            kind="CONFLICT" if conflict else "APPLY",
            detail={
                "resourceId": res.id,
                "baseVersion": base_version,
                "serverVersion": res.version,
                "applied": applied,
                "changes": changes,
            },
            created_at=utcnow(),
        )
    )
    return {"resourceId": res.id, "applied": applied, "conflict": conflict, "version": res.version}


# ------------------------------------------------------------------ pull / ack / status
def pull(db: Session, user: User, device_id: str | None, cursor: str | None) -> dict[str, Any]:
    since = parse_iso(cursor) if cursor else None
    now = utcnow()

    def changed(model: Any, col: Any) -> list[Any]:
        q = select(model)
        if since is not None:
            q = q.where(col > since - timedelta(seconds=2))
        return list(db.scalars(q))

    alerts = [alert_dict(a) for a in changed(Alert, Alert.updated_at)]
    shelters = [shelter_dict(s) for s in changed(Shelter, Shelter.updated_at)]
    hazards = (
        [hazard_dict(h) for h in db.scalars(select(Hazard))]
        if since is None or any(True for _ in changed(Hazard, Hazard.updated_at))
        else []
    )
    closures = [closure_dict(c) for c in changed(RoadClosure, RoadClosure.updated_at)]
    incidents_q = (
        select(Incident).where(Incident.updated_at > (since - timedelta(seconds=2)))
        if since
        else select(Incident).where(Incident.status.notin_(("RESOLVED", "CLOSED")))
    )
    public = user.role == "CITIZEN"
    incidents = []
    for i in db.scalars(incidents_q.limit(300)):
        d = incident_dict(i)
        if public:
            # Citizens see the hazard picture, not other people's details.
            d = {
                k: d[k]
                for k in (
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
                )
            } | {
                "lat": round(i.lat, 3),
                "lng": round(i.lng, 3),
            }
        incidents.append(d)
    missions = []
    if user.responder_id:
        for a in db.scalars(select(ResourceAssignment).where(ResourceAssignment.responder_id == user.responder_id)):
            inc = db.get(Incident, a.incident_id)
            missions.append(
                {**assignment_dict(a, db.get(Resource, a.resource_id)), "incident": incident_dict(inc) if inc else None}
            )
    mine = []
    msgs = select(Message).where((Message.source_user_id == user.id) | (Message.source_device_id == (device_id or "-")))
    for m in db.scalars(msgs.order_by(Message.received_at.desc()).limit(100)):
        inc = db.get(Incident, m.result_ref.get("incidentId")) if m.result_ref.get("incidentId") else None
        mine.append(
            {
                "packetId": m.id,
                "status": m.status,
                "receivedAt": iso(m.received_at),
                "incidentId": inc.id if inc else None,
                "incidentStatus": inc.status if inc else None,
                "priority": inc.priority if inc else None,
                "acknowledgedAt": iso(inc.acknowledged_at) if inc else None,
                "hopCount": m.hop_count,
            }
        )
    family = field_service.family_view(db, user) if user.role == "CITIZEN" else []
    needs = [n for n in db.scalars(select(Need).where(Need.status != "FULFILLED"))] if not public else []
    db.add(
        SyncEvent(
            id=new_id("SYN"),
            device_id=device_id,
            user_id=user.id,
            kind="PULL",
            detail={"cursor": cursor},
            created_at=now,
        )
    )
    from app.services.simulation_service import get_network

    net = get_network(db)
    return {
        "cursor": iso(now),
        "serverTime": iso(now),
        "full": since is None,
        "alerts": alerts,
        "shelters": shelters,
        "hazards": hazards,
        "closures": closures,
        "incidents": incidents,
        "missions": missions,
        "mySubmissions": mine,
        "family": family,
        "needs": [
            {"id": n.id, "type": n.type, "quantity": n.quantity, "unit": n.unit, "area": n.area, "status": n.status}
            for n in needs
        ],
        "fieldNetwork": net,
    }


def ack(db: Session, user: User, device_id: str | None, cursor: str | None, alert_ids: list[str]) -> dict[str, Any]:
    if device_id:
        dev = db.get(Device, device_id)
        if dev is not None and dev.user_id == user.id:
            dev.last_pull_cursor = cursor
            dev.last_seen_at = utcnow()
    db.add(
        SyncEvent(
            id=new_id("SYN"),
            device_id=device_id,
            user_id=user.id,
            kind="ACK",
            packets=len(alert_ids),
            detail={"cursor": cursor, "alertIds": alert_ids[:200]},
            created_at=utcnow(),
        )
    )
    return {"ok": True, "cursor": cursor}


def status(db: Session, device_id: str | None, packet_ids: list[str]) -> dict[str, Any]:
    from app.services.simulation_service import get_network

    dev = db.get(Device, device_id) if device_id else None
    packets = []
    for pid in packet_ids[:200]:
        m = db.get(Message, pid)
        packets.append(
            {
                "packetId": pid,
                "status": m.status if m else "UNKNOWN",
                "incidentId": m.result_ref.get("incidentId") if m else None,
                "receivedAt": iso(m.received_at) if m else None,
            }
        )
    last_push = (
        db.scalar(
            select(SyncEvent)
            .where(SyncEvent.device_id == device_id, SyncEvent.kind == "PUSH")
            .order_by(SyncEvent.created_at.desc())
            .limit(1)
        )
        if device_id
        else None
    )
    return {
        "serverTime": iso(utcnow()),
        "fieldNetwork": get_network(db),
        "device": {
            "id": dev.id,
            "lastSeenAt": iso(dev.last_seen_at),
            "lastPushAt": iso(last_push.created_at) if last_push else None,
        }
        if dev
        else None,
        "packets": packets,
    }


def reports_for_packet(db: Session, packet_id: str) -> list[IncidentReport]:
    return list(db.scalars(select(IncidentReport).where(IncidentReport.packet_id == packet_id)))
