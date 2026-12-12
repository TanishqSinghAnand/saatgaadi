"""Shelters, needs, missing persons, family safety - the citizen-facing records.

All create operations accept a client-generated id so offline retries are idempotent.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.timeutil import new_id, utcnow
from app.models import (
    FamilyContact,
    MissingPerson,
    MissingPersonSighting,
    Need,
    SafetyCheckin,
    Shelter,
    ShelterCheckin,
    User,
)
from app.services.geo import area_name
from app.services.serializers import missing_person_dict, need_dict, shelter_dict
from app.services.uow import queue_event

NEAR_CAPACITY = 0.85


def shelter_status_for(s: Shelter) -> str:
    if s.status in ("CLOSED", "UNSAFE"):
        return s.status
    return "FULL" if s.current_occupancy >= s.capacity else "OPEN"


def shelter_checkin(
    db: Session,
    shelter: Shelter,
    people: int,
    direction: str,
    user_id: str | None,
    checkin_id: str | None = None,
    packet_id: str | None = None,
    at: datetime | None = None,
) -> dict[str, Any]:
    if direction not in ("IN", "OUT"):
        raise ValueError("direction must be IN or OUT")
    if not 1 <= people <= 500:
        raise ValueError("people must be 1..500")
    cid = checkin_id or packet_id or new_id("SHC")
    existing = db.get(ShelterCheckin, cid)
    if existing:
        return {"duplicate": True, "shelter": shelter_dict(shelter), "warning": None}
    db.add(
        ShelterCheckin(
            id=cid,
            shelter_id=shelter.id,
            user_id=user_id,
            people_count=people,
            direction=direction,
            created_at=at or utcnow(),
            packet_id=packet_id,
        )
    )
    delta = people if direction == "IN" else -people
    # Check-ins are append-only deltas, so concurrent offline check-ins never conflict.
    shelter.current_occupancy = max(0, shelter.current_occupancy + delta)
    shelter.status = shelter_status_for(shelter)
    shelter.updated_at = utcnow()
    shelter.version += 1
    ratio = shelter.current_occupancy / max(1, shelter.capacity)
    warning = None
    if ratio >= 1:
        warning = f"{shelter.name} is FULL ({shelter.current_occupancy}/{shelter.capacity})"
    elif ratio >= NEAR_CAPACITY:
        warning = f"{shelter.name} is near capacity ({round(ratio * 100)}%)"
    queue_event(db, "SHELTER_UPDATED", shelter_dict(shelter), ("command", "responders"))
    return {"duplicate": False, "shelter": shelter_dict(shelter), "warning": warning}


def create_need(
    db: Session, data: dict[str, Any], user_id: str | None, need_id: str | None = None, packet_id: str | None = None
) -> Need:
    nid = need_id or packet_id or new_id("NED")
    existing = db.get(Need, nid)
    if existing:
        return existing
    n = Need(
        id=nid,
        type=data["type"],
        quantity=float(data.get("quantity") or 1),
        unit=str(data.get("unit") or "units")[:24],
        lat=float(data["lat"]),
        lng=float(data["lng"]),
        area=area_name(float(data["lat"]), float(data["lng"])),
        shelter_id=data.get("shelterId"),
        note=(data.get("note") or None),
        requested_by=user_id,
        packet_id=packet_id,
        created_at=utcnow(),
        updated_at=utcnow(),
    )
    db.add(n)
    queue_event(db, "NEED_UPDATED", need_dict(n))
    return n


def create_missing_person(
    db: Session, data: dict[str, Any], reporter: str | None, mp_id: str | None = None
) -> MissingPerson:
    mid = mp_id or new_id("MP")
    existing = db.get(MissingPerson, mid)
    if existing:
        return existing
    lat, lng = data.get("lastKnownLat"), data.get("lastKnownLng")
    m = MissingPerson(
        id=mid,
        name=str(data["name"])[:120],
        age=data.get("age"),
        gender=data.get("gender"),
        photo_media_id=data.get("photoMediaId"),
        last_known_lat=lat,
        last_known_lng=lng,
        area=area_name(lat, lng) if lat is not None and lng is not None else data.get("area"),
        last_seen_at=data.get("lastSeenAt") or utcnow(),
        clothing=data.get("clothing"),
        description=data.get("description"),
        contact=data.get("contact"),
        reporter_user_id=reporter,
        status="MISSING",
        created_at=utcnow(),
        updated_at=utcnow(),
    )
    db.add(m)
    queue_event(db, "MISSING_PERSON_UPDATED", {"id": m.id, "status": m.status, "area": m.area})
    return m


SIGHTING_FLOW = {"REPORTED": "SIGHTING_REPORTED", "POSSIBLE_MATCH": "POSSIBLE_MATCH", "VERIFIED": "VERIFIED"}


def add_sighting(
    db: Session, mp: MissingPerson, data: dict[str, Any], reporter: str | None, sighting_id: str | None = None
) -> MissingPersonSighting:
    sid = sighting_id or new_id("SGT")
    existing = db.get(MissingPersonSighting, sid)
    if existing:
        return existing
    lat, lng = data.get("lat"), data.get("lng")
    s = MissingPersonSighting(
        id=sid,
        missing_person_id=mp.id,
        lat=lat,
        lng=lng,
        area=area_name(lat, lng) if lat is not None and lng is not None else None,
        seen_at=data.get("seenAt") or utcnow(),
        description=data.get("description"),
        reporter_user_id=reporter,
        status="REPORTED",
        created_at=utcnow(),
    )
    db.add(s)
    if mp.status == "MISSING":
        mp.status = "SIGHTING_REPORTED"
    mp.updated_at = utcnow()
    queue_event(db, "MISSING_PERSON_UPDATED", {"id": mp.id, "status": mp.status, "area": mp.area})
    return s


def set_sighting_status(db: Session, mp: MissingPerson, s: MissingPersonSighting, status: str, by: str) -> None:
    s.status = status
    s.verified_by = by if status in ("VERIFIED", "REJECTED", "POSSIBLE_MATCH") else s.verified_by
    if status in SIGHTING_FLOW:
        rank = ["MISSING", "SIGHTING_REPORTED", "POSSIBLE_MATCH", "VERIFIED", "RESOLVED"]
        target = SIGHTING_FLOW[status]
        if rank.index(target) > rank.index(mp.status):
            mp.status = target
    mp.updated_at = utcnow()
    queue_event(db, "MISSING_PERSON_UPDATED", {"id": mp.id, "status": mp.status, "area": mp.area})


def can_view_missing_details(user: User, mp: MissingPerson) -> bool:
    return user.role in ("RESPONDER", "COMMAND_CENTER", "ADMIN") or mp.reporter_user_id == user.id


def missing_view(db: Session, user: User, mp: MissingPerson, with_sightings: bool = True) -> dict[str, Any]:
    restricted = not can_view_missing_details(user, mp)
    sightings = (
        list(db.scalars(select(MissingPersonSighting).where(MissingPersonSighting.missing_person_id == mp.id)))
        if with_sightings
        else None
    )
    return missing_person_dict(mp, restricted, sightings)


def safety_checkin(
    db: Session,
    user: User,
    status: str,
    lat: float | None,
    lng: float | None,
    note: str | None,
    checkin_id: str | None = None,
    packet_id: str | None = None,
    at: datetime | None = None,
) -> SafetyCheckin:
    if status not in ("SAFE", "NEEDS_HELP", "UNKNOWN"):
        raise ValueError("invalid safety status")
    cid = checkin_id or packet_id or new_id("SAF")
    existing = db.get(SafetyCheckin, cid)
    if existing:
        return existing
    s = SafetyCheckin(
        id=cid,
        user_id=user.id,
        status=status,
        lat=lat,
        lng=lng,
        area=area_name(lat, lng),
        note=(note or None),
        created_at=at or utcnow(),
        packet_id=packet_id,
    )
    db.add(s)
    return s


def family_view(db: Session, user: User) -> list[dict[str, Any]]:
    """Family members + their latest status. Mutual consent required; only a coarse area is shared."""
    out = []
    for c in db.scalars(select(FamilyContact).where(FamilyContact.owner_user_id == user.id)):
        accepted = False
        status, area, updated = "UNKNOWN", None, None
        if c.contact_user_id:
            reverse = db.scalar(
                select(FamilyContact).where(
                    FamilyContact.owner_user_id == c.contact_user_id, FamilyContact.contact_user_id == user.id
                )
            )
            accepted = reverse is not None
            if accepted:
                latest = db.scalar(
                    select(SafetyCheckin)
                    .where(SafetyCheckin.user_id == c.contact_user_id)
                    .order_by(SafetyCheckin.created_at.desc())
                    .limit(1)
                )
                if latest:
                    status, area, updated = latest.status, latest.area, latest.created_at
        out.append(
            {
                "contactId": c.id,
                "userId": c.contact_user_id if accepted else None,
                "name": c.name,
                "relation": c.relation,
                "accepted": accepted,
                "status": status,
                "area": area,
                "updatedAt": updated.isoformat() if updated else None,
                "note": None if accepted else "Waiting for them to add you back (mutual consent)",
            }
        )
    return out
