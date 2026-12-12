"""Official alerts: lifecycle, alert -> action recommendations, and a CAP 1.2 adapter.

Demo alerts are composed in the command center and labelled SIMULATED. Real official
feeds can be integrated through the CAP adapter (India's SACHET platform and most
national alerting systems publish the OASIS Common Alerting Protocol); only point
ALERT_FEED_URL at a feed you are authorised to consume.
"""

from __future__ import annotations

import logging
import xml.etree.ElementTree as ET
from datetime import timedelta
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import log_event
from app.core.timeutil import new_id, parse_iso, utcnow
from app.db.types import polygon_wkt
from app.models import Alert, RoadClosure, Shelter, User
from app.services.ai_service import dictionary_translate, get_ai
from app.services.audit import audit
from app.services.geo import haversine_m, point_in_geometry, scenario
from app.services.ops_context import current_model
from app.services.routing_service import plan_evacuation
from app.services.serializers import alert_dict, shelter_dict
from app.services.uow import queue_event

log = logging.getLogger("disasteros.alerts")
CAP_NS = "urn:oasis:names:tc:emergency:cap:1.2"
MAX_FEED_BYTES = 2 * 1024 * 1024


def expire_old(db: Session) -> int:
    now = utcnow()
    n = 0
    for a in db.scalars(select(Alert).where(Alert.status.in_(("ACTIVE", "UPDATED")), Alert.expires_at.is_not(None))):
        if a.expires_at and a.expires_at < now:
            a.status = "EXPIRED"
            a.updated_at = now
            a.version += 1
            queue_event(db, "ALERT_UPDATED", alert_dict(a), ("command", "responders"))
            n += 1
    return n


def active_alerts(db: Session) -> list[Alert]:
    return list(
        db.scalars(select(Alert).where(Alert.status.in_(("ACTIVE", "UPDATED"))).order_by(Alert.effective_at.desc()))
    )


def _translations(title: str, instructions: str) -> dict[str, Any]:
    ai = get_ai()
    out: dict[str, Any] = {}
    for lang in ("hi", "pa"):
        t = ai.translate(title, lang)
        i = ai.translate(instructions, lang) if instructions else {"text": "", "engine": t["engine"]}
        out[lang] = {"title": t["text"], "instructions": i["text"], "engine": t["engine"]}
    return out


def _shelter_inputs(db: Session) -> list[dict[str, Any]]:
    return [shelter_dict(s) for s in db.scalars(select(Shelter))]


def recommended_shelter_for_area(db: Session, polygon: list[Any] | None) -> str | None:
    """Best shelter outside the alert area, from the alert polygon's centre."""
    if not polygon:
        return None
    ring = polygon[0] if polygon and isinstance(polygon[0][0], list) else polygon
    lat = sum(p[1] for p in ring) / len(ring)
    lng = sum(p[0] for p in ring) / len(ring)
    model, hazards = current_model(db)
    shelters = [s for s in _shelter_inputs(db) if not point_in_geometry(s["lat"], s["lng"], [ring])]
    plan = plan_evacuation(model, hazards, lat, lng, shelters, people=1)
    return plan["best"]["shelter"]["id"] if plan["best"] else None


def create_alert(db: Session, data: dict[str, Any], user: User | None, simulated: bool = True) -> Alert:
    now = utcnow()
    polygon = data.get("polygon")
    effective = parse_iso(data.get("effectiveAt")) or now
    expires = (
        parse_iso(data.get("expiresAt"))
        if data.get("expiresAt")
        else (now + timedelta(minutes=int(data.get("expiresInMin") or 720)))
    )
    a = Alert(
        id=data.get("id") or new_id("ALT"),
        external_id=data.get("externalId"),
        title=data["title"][:200],
        description=data.get("description", "")[:4000],
        source=data.get("source")
        or ("DEMO - Command Centre (simulated official alert)" if simulated else "Official feed"),
        hazard=data.get("hazard", "OTHER"),
        severity=data.get("severity", "UNKNOWN"),
        urgency=data.get("urgency", "UNKNOWN"),
        certainty=data.get("certainty", "UNKNOWN"),
        effective_at=effective,
        expires_at=expires,
        area_desc=data.get("areaDesc", "")[:300],
        polygon=[polygon] if polygon and not isinstance(polygon[0][0], list) else polygon,
        instructions=data.get("instructions", "")[:2000],
        avoid_roads=list(data.get("avoidRoads") or [])[:20],
        status=data.get("status", "ACTIVE"),
        is_simulated=simulated,
        created_by=user.id if user else None,
        created_at=now,
        updated_at=now,
        is_demo=bool(data.get("isDemo", simulated)),
    )
    ring = a.polygon[0] if a.polygon else None
    a.geometry = polygon_wkt([ring]) if ring else None
    a.recommended_shelter_id = data.get("recommendedShelterId") or recommended_shelter_for_area(db, a.polygon)
    a.translations = _translations(a.title, a.instructions)
    db.add(a)
    if user:
        audit(
            db, user, "alert.created", "alert", a.id, {"title": a.title, "severity": a.severity, "simulated": simulated}
        )
    log_event(log, "alert created", alert=a.id, severity=a.severity, simulated=simulated)
    queue_event(db, "ALERT_CREATED", alert_dict(a), ("command", "responders"))
    return a


def update_alert_status(db: Session, a: Alert, status: str, user: User, changes: dict[str, Any] | None = None) -> Alert:
    if status not in ("ACTIVE", "UPDATED", "EXPIRED", "CANCELLED"):
        raise ValueError("invalid alert status")
    for k, attr in (
        ("instructions", "instructions"),
        ("description", "description"),
        ("severity", "severity"),
        ("title", "title"),
    ):
        if changes and changes.get(k):
            setattr(a, attr, changes[k])
    a.status = status
    a.version += 1
    a.updated_at = utcnow()
    audit(db, user, f"alert.{status.lower()}", "alert", a.id, {"status": status})
    queue_event(db, "ALERT_UPDATED", alert_dict(a), ("command", "responders"))
    return a


def issue_flood_warning(db: Session, user: User | None) -> Alert:
    tpl = dict(scenario()["floodWarningTemplate"])
    existing = db.get(Alert, tpl["id"])
    if existing:
        existing.status = "ACTIVE"
        existing.effective_at = utcnow()
        existing.expires_at = utcnow() + timedelta(minutes=tpl.get("expiresInMin", 720))
        existing.updated_at = utcnow()
        existing.version += 1
        queue_event(db, "ALERT_UPDATED", alert_dict(existing), ("command", "responders"))
        return existing
    return create_alert(db, {**tpl, "isDemo": True}, user, simulated=True)


def alert_actions(db: Session, lat: float, lng: float, people: int = 1) -> list[dict[str, Any]]:
    """Alert -> action: for each active alert, is this point inside, where to go, what to avoid."""
    expire_old(db)
    out = []
    model, hazards = current_model(db)
    shelters = _shelter_inputs(db)
    plan = None
    in_hazard = any(point_in_geometry(lat, lng, h.geometry) for h in hazards)
    for a in active_alerts(db):
        inside = bool(a.polygon) and point_in_geometry(lat, lng, a.polygon)
        action: dict[str, Any] | None = None
        if inside and a.severity not in ("EXTREME", "SEVERE") and not in_hazard:
            # Advisory-level alert: inform, do not trigger an evacuation.
            action = {
                "moveTo": None,
                "route": None,
                "avoidRoads": list(a.avoid_roads),
                "message": "Stay alert and follow the instructions",
                "steps": [a.instructions] if a.instructions else [],
            }
        elif inside:
            if plan is None:
                plan = plan_evacuation(model, hazards, lat, lng, shelters, people=people)
            best = plan["best"]
            closures = [
                c.road_name
                for c in db.scalars(select(RoadClosure).where(RoadClosure.status != "OPEN"))
                if haversine_m(lat, lng, c.lat, c.lng) < 5000
            ]
            avoid = list(dict.fromkeys([*a.avoid_roads, *closures]))[:6]
            action = {
                "moveTo": best["shelter"] if best else None,
                "route": {
                    k: best["route"][k] for k in ("distanceM", "etaMin", "viaSummary", "geometry", "roads", "avoided")
                }
                if best
                else None,
                "avoidRoads": avoid,
                "message": f"Move to {best['shelter']['name']}" if best else "Move to higher ground and send SOS",
                "steps": plan["steps"],
            }
        out.append({"alert": alert_dict(a), "inside": inside, "action": action})
    return out


# ------------------------------------------------------------------ CAP 1.2 adapter
def parse_cap(xml_text: str) -> list[dict[str, Any]]:
    """Parse CAP 1.2 <alert> documents (standalone or embedded in a feed) into alert dicts."""
    if len(xml_text.encode("utf-8")) > MAX_FEED_BYTES:
        raise ValueError("feed too large")
    if "<!DOCTYPE" in xml_text or "<!ENTITY" in xml_text:
        raise ValueError("DTDs are not allowed in CAP input")
    root = ET.fromstring(xml_text)  # noqa: S314
    alerts = [root] if root.tag == f"{{{CAP_NS}}}alert" else list(root.iter(f"{{{CAP_NS}}}alert"))
    out = []

    def txt(el: ET.Element | None, name: str) -> str:
        if el is None:
            return ""
        child = el.find(f"{{{CAP_NS}}}{name}")
        return (child.text or "").strip() if child is not None and child.text else ""

    for al in alerts:
        identifier = txt(al, "identifier")
        msg_type = txt(al, "msgType")
        info = al.find(f"{{{CAP_NS}}}info")
        if info is None or not identifier:
            continue
        area = info.find(f"{{{CAP_NS}}}area")
        polygon = None
        poly_text = txt(area, "polygon")
        if poly_text:
            ring = []
            for pair in poly_text.split():
                la, ln = pair.split(",")[:2]
                ring.append([float(ln), float(la)])
            polygon = [ring]
        event = txt(info, "event").lower()
        hazard = (
            "FLOOD"
            if "flood" in event or "rain" in event
            else "FIRE"
            if "fire" in event
            else "LANDSLIDE"
            if "landslide" in event
            else "EARTHQUAKE"
            if "earthquake" in event
            else "STORM"
            if "storm" in event or "cyclone" in event
            else "OTHER"
        )
        out.append(
            {
                "externalId": identifier,
                "title": txt(info, "headline") or txt(info, "event") or "Official alert",
                "description": txt(info, "description"),
                "instructions": txt(info, "instruction"),
                "source": txt(info, "senderName") or txt(al, "sender") or "CAP feed",
                "hazard": hazard,
                "severity": (txt(info, "severity") or "Unknown").upper(),
                "urgency": (txt(info, "urgency") or "Unknown").upper(),
                "certainty": (txt(info, "certainty") or "Unknown").upper(),
                "effectiveAt": txt(info, "effective") or txt(info, "onset") or txt(al, "sent"),
                "expiresAt": txt(info, "expires") or None,
                "areaDesc": txt(area, "areaDesc"),
                "polygon": polygon,
                "status": "CANCELLED" if msg_type == "Cancel" else ("UPDATED" if msg_type == "Update" else "ACTIVE"),
            }
        )
    return out


def import_cap(db: Session, xml_text: str, user: User | None) -> list[Alert]:
    imported = []
    for data in parse_cap(xml_text):
        existing = db.scalar(select(Alert).where(Alert.external_id == data["externalId"]))
        if existing:
            existing.status = data["status"]
            existing.version += 1
            existing.updated_at = utcnow()
            imported.append(existing)
            continue
        imported.append(create_alert(db, data, user, simulated=False))
    return imported


class FeedUnavailable(Exception):
    """The configured official feed could not be fetched (network, HTTP error or too large)."""


def fetch_official_feed(db: Session, user: User | None) -> list[Alert]:
    """Import the operator-configured official CAP feed (ALERT_FEED_URL), e.g. a state SACHET feed.

    Only the configured URL is fetched - no scraping. Raises LookupError when no feed is configured,
    FeedUnavailable when it cannot be fetched and ValueError when the content is not valid CAP.
    """
    url = get_settings().alert_feed_url
    if not url:
        raise LookupError("ALERT_FEED_URL is not configured")
    try:
        resp = httpx.get(url, timeout=10.0, headers={"Accept": "application/cap+xml, application/xml, text/xml"})
        resp.raise_for_status()
    except httpx.HTTPError as exc:
        log_event(log, "official alert feed unavailable", logging.WARNING, error=str(exc))
        raise FeedUnavailable(str(exc)) from exc
    if len(resp.content) > MAX_FEED_BYTES:
        raise FeedUnavailable("feed too large")
    return import_cap(db, resp.text, user)


def preview(data: dict[str, Any]) -> dict[str, Any]:
    """Exactly what a citizen receives, in all three languages (dictionary fallback, labelled)."""
    title, instr = data.get("title", ""), data.get("instructions", "")
    return {
        "en": {"title": title, "instructions": instr},
        "hi": {
            "title": dictionary_translate(title, "hi")["text"],
            "instructions": dictionary_translate(instr, "hi")["text"],
            "engine": "dictionary-v1",
        },
        "pa": {
            "title": dictionary_translate(title, "pa")["text"],
            "instructions": dictionary_translate(instr, "pa")["text"],
            "engine": "dictionary-v1",
        },
    }
