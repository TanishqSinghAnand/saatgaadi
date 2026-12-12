"""Provenance, corroboration, confidence and conflicting-evidence handling.

Not all reports are equal: official > responder-verified > several independent
citizens > one citizen, and unconfirmed information decays with age. Contradictory
reports (road open vs blocked) are never overwritten - both counts are kept and an
operational recommendation is derived (safety first: treat as blocked until verified).
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from app.core.timeutil import iso, utcnow
from app.models import Incident, IncidentReport, RoadClosure

STALE_AFTER = timedelta(hours=6)


def confidence_level(c: float) -> str:
    if c >= 0.75:
        return "HIGH"
    if c >= 0.45:
        return "MEDIUM"
    return "LOW"


def recompute(incident: Incident, reports: list[IncidentReport], manual: str | None = None) -> dict[str, Any]:
    """Update verification fields in place; returns a summary of what changed."""
    before = (incident.verification_status, round(incident.confidence, 2))
    citizen = [r for r in reports if r.source in ("CITIZEN", "SENSOR", "SIMULATION")]
    responder = [r for r in reports if r.source == "RESPONDER"]
    official = [r for r in reports if r.source == "OFFICIAL"]
    independent_citizens = len({r.reporter_user_id or r.device_id or r.id for r in citizen})

    claims: dict[str, int] = {}
    for r in reports:
        if r.road_claim:
            claims[r.road_claim] = claims.get(r.road_claim, 0) + 1
    verified_claims = sorted((r for r in responder + official if r.road_claim), key=lambda r: r.reported_at)
    last_verified_claim = verified_claims[-1] if verified_claims else None
    conflicting = claims.get("BLOCKED", 0) > 0 and claims.get("OPEN", 0) > 0

    incident.report_count = len(reports)
    incident.responder_confirmations = len(responder)
    incident.official_confirmations = len(official)

    if manual:
        status = manual
    elif incident.verification_status == "FALSE_REPORT":
        status = "FALSE_REPORT"
    elif official:
        status = "OFFICIAL"
    elif responder or incident.verification_status == "RESPONDER_VERIFIED":
        status = "RESPONDER_VERIFIED"
    elif conflicting:
        status = "DISPUTED"
    elif independent_citizens >= 2:
        status = "CORROBORATED"
    else:
        status = "UNVERIFIED"
    incident.verification_status = status

    if status == "OFFICIAL":
        conf = 0.95
    elif status == "RESPONDER_VERIFIED":
        conf = 0.88
    elif status == "FALSE_REPORT":
        conf = 0.05
    elif status == "DISPUTED":
        total = claims.get("BLOCKED", 0) + claims.get("OPEN", 0)
        conf = 0.7 * max(claims.get("BLOCKED", 0), claims.get("OPEN", 0)) / max(1, total)
    else:
        conf = min(0.8, 0.35 + 0.12 * max(0, independent_citizens - 1))
    if status in ("UNVERIFIED", "CORROBORATED", "DISPUTED") and utcnow() - incident.last_report_at > STALE_AFTER:
        conf *= 0.6
    incident.confidence = round(conf, 2)

    ts = [r.reported_at for r in responder + official]
    if ts:
        latest = max(ts)
        if incident.last_verified_at is None or latest > incident.last_verified_at:
            incident.last_verified_at = latest
    incident.source = "OFFICIAL" if official else ("RESPONDER" if responder else "CITIZEN")

    if claims:
        if last_verified_claim is not None:
            mins = int((utcnow() - last_verified_claim.reported_at).total_seconds() // 60)
            rec = f"{'OFFICIAL' if last_verified_claim.source == 'OFFICIAL' else 'RESPONDER'} VERIFIED {last_verified_claim.road_claim} {mins} MIN AGO"
            if last_verified_claim.road_claim == "OPEN" and claims.get("BLOCKED", 0):
                later_blocked = [
                    r for r in reports if r.road_claim == "BLOCKED" and r.reported_at > last_verified_claim.reported_at
                ]
                if later_blocked:
                    rec = f"NEWER BLOCKED REPORTS ({len(later_blocked)}) SINCE VERIFICATION - RE-VERIFY"
        elif claims.get("BLOCKED", 0):
            rec = "TREAT AS BLOCKED UNTIL VERIFIED"
        else:
            rec = "REPORTED OPEN (CITIZEN REPORTS ONLY)"
        incident.conflict = {
            "claims": claims,
            "conflicting": conflicting,
            "lastResponderVerificationAt": iso(last_verified_claim.reported_at) if last_verified_claim else None,
            "recommendation": rec,
        }
    return {
        "changed": before != (incident.verification_status, round(incident.confidence, 2)),
        "becameDisputed": conflicting and before[0] != "DISPUTED" and status == "DISPUTED",
        "status": status,
        "lastVerifiedClaim": last_verified_claim.road_claim if last_verified_claim else None,
        "claims": claims,
    }


def apply_to_closure(closure: RoadClosure, summary: dict[str, Any], last_verified_at: Any) -> str | None:
    """Mirror road-status evidence onto its closure; returns the new status if it changed."""
    old = closure.status
    closure.claims = dict(summary.get("claims") or {})
    verified = summary.get("lastVerifiedClaim")
    if verified == "BLOCKED":
        closure.status = "CLOSED"
        closure.verified_at = last_verified_at
    elif verified == "OPEN":
        closure.status = "OPEN"
        closure.verified_at = last_verified_at
    elif closure.claims.get("BLOCKED", 0) > 0:
        closure.status = "UNCERTAIN" if closure.status != "CLOSED" else "CLOSED"
    else:
        closure.status = "OPEN"
    closure.updated_at = utcnow()
    return closure.status if closure.status != old else None


def badge(incident: Incident) -> str:
    if incident.verification_status == "OFFICIAL":
        return "OFFICIAL"
    if incident.verification_status == "RESPONDER_VERIFIED":
        return "RESPONDER_VERIFIED"
    if incident.verification_status == "DISPUTED":
        return "CONFLICTING"
    if incident.verification_status == "CORROBORATED":
        return "MULTIPLE_CORROBORATING"
    if incident.verification_status == "FALSE_REPORT":
        return "FALSE_REPORT"
    return "CITIZEN_REPORT"


def is_stale(incident: Incident) -> bool:
    return (
        incident.status not in ("RESOLVED", "CLOSED")
        and incident.verification_status in ("UNVERIFIED", "CORROBORATED", "DISPUTED")
        and utcnow() - incident.last_report_at > STALE_AFTER
    )
