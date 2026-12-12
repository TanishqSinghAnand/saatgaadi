from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import COMMAND, api_error, get_current_user, require_roles
from app.db.base import get_db
from app.models import Alert, User
from app.schemas.requests import AlertIn, AlertStatusIn
from app.services import alert_service
from app.services.serializers import alert_dict
from app.services.uow import commit

router = APIRouter(tags=["alerts"])


@router.get("/alerts")
def list_alerts(
    include_inactive: bool = False, _: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[dict[str, Any]]:
    alert_service.expire_old(db)
    commit(db)
    q = select(Alert).order_by(Alert.effective_at.desc())
    if not include_inactive:
        q = q.where(Alert.status.in_(("ACTIVE", "UPDATED")))
    return [alert_dict(a) for a in db.scalars(q)]


@router.get("/alerts/for-location")
def alerts_for_location(
    lat: float = Query(ge=-90, le=90),
    lng: float = Query(ge=-180, le=180),
    people: int = Query(1, ge=1, le=500),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    """Alert -> action: am I inside, where do I go, which roads do I avoid."""
    out = alert_service.alert_actions(db, lat, lng, people)
    commit(db)
    return out


@router.post("/alerts/preview")
def preview(body: AlertIn, _: User = Depends(require_roles(*COMMAND))) -> dict[str, Any]:
    return alert_service.preview(body.model_dump(by_alias=True))


@router.post("/alerts", status_code=201)
def create(
    body: AlertIn, user: User = Depends(require_roles(*COMMAND)), db: Session = Depends(get_db)
) -> dict[str, Any]:
    data = body.model_dump(by_alias=True)
    data["polygon"] = [data["polygon"]]
    for k in ("effectiveAt", "expiresAt"):
        if data.get(k):
            data[k] = data[k].isoformat()
    a = alert_service.create_alert(db, data, user, simulated=True)
    commit(db)
    return alert_dict(a)


@router.post("/alerts/flood-warning-template", status_code=201)
def issue_template(user: User = Depends(require_roles(*COMMAND)), db: Session = Depends(get_db)) -> dict[str, Any]:
    a = alert_service.issue_flood_warning(db, user)
    commit(db)
    return alert_dict(a)


@router.post("/alerts/{alert_id}/status")
def set_status(
    alert_id: str, body: AlertStatusIn, user: User = Depends(require_roles(*COMMAND)), db: Session = Depends(get_db)
) -> dict[str, Any]:
    a = db.get(Alert, alert_id)
    if a is None:
        raise api_error(404, "NOT_FOUND", "alert not found")
    alert_service.update_alert_status(db, a, body.status, user, body.model_dump(exclude_none=True))
    commit(db)
    return alert_dict(a)


@router.post("/alerts/fetch-feed")
def fetch_feed(user: User = Depends(require_roles(*COMMAND)), db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    """Pull the configured official CAP feed (ALERT_FEED_URL) now. Official alerts are never invented."""
    try:
        alerts = alert_service.fetch_official_feed(db, user)
    except LookupError as exc:
        raise api_error(409, "FEED_NOT_CONFIGURED", str(exc)) from exc
    except alert_service.FeedUnavailable as exc:
        raise api_error(502, "FEED_UNAVAILABLE", f"official feed unavailable: {exc}") from exc
    except ValueError as exc:
        raise api_error(422, "INVALID_CAP", str(exc)) from exc
    commit(db)
    return [alert_dict(a) for a in alerts]


@router.post("/alerts/import-cap")
async def import_cap(
    request: Request, user: User = Depends(require_roles(*COMMAND)), db: Session = Depends(get_db)
) -> list[dict[str, Any]]:
    """Import CAP 1.2 XML from an authorised official source (body = XML)."""
    raw = await request.body()
    if len(raw) > alert_service.MAX_FEED_BYTES:
        raise api_error(413, "TOO_LARGE", "feed too large")
    try:
        alerts = alert_service.import_cap(db, raw.decode("utf-8"), user)
    except (ValueError, UnicodeDecodeError) as exc:
        raise api_error(422, "INVALID_CAP", str(exc)) from exc
    except Exception as exc:
        raise api_error(422, "INVALID_CAP", f"could not parse CAP: {type(exc).__name__}") from exc
    commit(db)
    return [alert_dict(a) for a in alerts]
