"""Missing persons (role-based visibility) and family safety (mutual consent, area-only)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import FIELD_STAFF, api_error, get_current_user, require_roles
from app.core.timeutil import new_id, utcnow
from app.db.base import get_db
from app.models import FamilyContact, MissingPerson, MissingPersonSighting, User
from app.schemas.requests import FamilyAddIn, MissingPersonIn, MissingResolveIn, SafetyIn, SightingIn, SightingStatusIn
from app.services import field_service
from app.services.audit import audit
from app.services.uow import commit, queue_event

router = APIRouter()


def _mp(db: Session, mp_id: str) -> MissingPerson:
    mp = db.get(MissingPerson, mp_id)
    if mp is None:
        raise api_error(404, "NOT_FOUND", "missing person not found")
    return mp


@router.get("/missing-persons", tags=["missing-persons"])
def list_missing(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    rows = db.scalars(select(MissingPerson).order_by(MissingPerson.updated_at.desc()))
    return [field_service.missing_view(db, user, m) for m in rows]


@router.post("/missing-persons", status_code=201, tags=["missing-persons"])
def report_missing(
    body: MissingPersonIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    data = body.model_dump(by_alias=True)
    m = field_service.create_missing_person(db, data, user.id, mp_id=f"MP-{body.client_id}" if body.client_id else None)
    audit(db, user, "missing_person.reported", "missing_person", m.id, {})
    commit(db)
    return field_service.missing_view(db, user, m)


@router.get("/missing-persons/{mp_id}", tags=["missing-persons"])
def get_missing(mp_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict[str, Any]:
    mp = _mp(db, mp_id)
    if field_service.can_view_missing_details(user, mp) and user.role != "CITIZEN":
        # Access to sensitive personal details is itself audited.
        audit(db, user, "missing_person.viewed", "missing_person", mp.id, {})
        commit(db)
    return field_service.missing_view(db, user, mp)


@router.post("/missing-persons/{mp_id}/sightings", status_code=201, tags=["missing-persons"])
def add_sighting(
    mp_id: str, body: SightingIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    mp = _mp(db, mp_id)
    if mp.status == "RESOLVED":
        raise api_error(409, "RESOLVED", "case already resolved")
    s = field_service.add_sighting(db, mp, body.model_dump(by_alias=True), user.id)
    audit(db, user, "missing_person.sighting", "missing_person", mp.id, {"sightingId": s.id})
    commit(db)
    return field_service.missing_view(db, user, mp)


@router.post("/missing-persons/{mp_id}/sightings/{sighting_id}/status", tags=["missing-persons"])
def sighting_status(
    mp_id: str,
    sighting_id: str,
    body: SightingStatusIn,
    user: User = Depends(require_roles(*FIELD_STAFF)),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    mp = _mp(db, mp_id)
    s = db.get(MissingPersonSighting, sighting_id)
    if s is None or s.missing_person_id != mp.id:
        raise api_error(404, "NOT_FOUND", "sighting not found")
    field_service.set_sighting_status(db, mp, s, body.status, user.name)
    audit(
        db, user, "missing_person.sighting_status", "missing_person", mp.id, {"sightingId": s.id, "status": body.status}
    )
    commit(db)
    return field_service.missing_view(db, user, mp)


@router.post("/missing-persons/{mp_id}/resolve", tags=["missing-persons"])
def resolve_missing(
    mp_id: str, body: MissingResolveIn, user: User = Depends(require_roles(*FIELD_STAFF)), db: Session = Depends(get_db)
) -> dict[str, Any]:
    mp = _mp(db, mp_id)
    mp.status = "RESOLVED"
    mp.resolution = body.resolution
    mp.updated_at = utcnow()
    audit(db, user, "missing_person.resolved", "missing_person", mp.id, {"resolution": body.resolution})
    queue_event(db, "MISSING_PERSON_UPDATED", {"id": mp.id, "status": mp.status, "area": mp.area})
    commit(db)
    return field_service.missing_view(db, user, mp)


# ------------------------------------------------------------------ family + safety
@router.get("/family", tags=["family"])
def family(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    return field_service.family_view(db, user)


@router.post("/family", status_code=201, tags=["family"])
def add_family(
    body: FamilyAddIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[dict[str, Any]]:
    if body.email == user.email:
        raise api_error(422, "INVALID", "cannot add yourself")
    if db.scalar(
        select(FamilyContact).where(FamilyContact.owner_user_id == user.id, FamilyContact.contact_email == body.email)
    ):
        raise api_error(409, "EXISTS", "already in your family list")
    other = db.scalar(select(User).where(User.email == body.email))
    db.add(
        FamilyContact(
            id=new_id("FAM"),
            owner_user_id=user.id,
            contact_user_id=other.id if other else None,
            contact_email=body.email,
            name=body.name,
            relation=body.relation,
        )
    )
    commit(db)
    return field_service.family_view(db, user)


@router.delete("/family/{contact_id}", tags=["family"])
def remove_family(
    contact_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[dict[str, Any]]:
    c = db.get(FamilyContact, contact_id)
    if c is None or c.owner_user_id != user.id:
        raise api_error(404, "NOT_FOUND", "contact not found")
    db.delete(c)
    commit(db)
    return field_service.family_view(db, user)


@router.post("/safety", status_code=201, tags=["family"])
def safety(body: SafetyIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict[str, Any]:
    """ "I'm Safe" / "Needs help". Only the sector is shared with family, never exact coordinates."""
    s = field_service.safety_checkin(db, user, body.status, body.lat, body.lng, body.note, checkin_id=body.client_id)
    commit(db)
    return {"id": s.id, "status": s.status, "area": s.area, "createdAt": s.created_at.isoformat()}
