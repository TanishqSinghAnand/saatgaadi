"""Deterministic, explainable triage (Python port of packages/shared/src/triage/triage.ts).

Weights come from data/rules/triage.json (shared with the phones). Every matched
factor is returned so the reason for a priority is never hidden.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from app.core.timeutil import utcnow
from app.services.geo import triage_rules


@dataclass
class TriageInput:
    type: str
    is_sos: bool = False
    people_affected: int = 0
    injured: int = 0
    critical_medical: bool = False
    trapped: bool = False
    vulnerable: bool = False
    isolated: bool = False
    hazard_severity: str | None = None
    hazard_name: str | None = None
    reported_at: datetime | None = None
    verification: str = "UNVERIFIED"
    now: datetime | None = None


@dataclass
class TriageResult:
    priority: str
    score: int
    factors: list[dict[str, Any]] = field(default_factory=list)
    engine: str = "triage-v1"

    def as_dict(self) -> dict[str, Any]:
        return {"priority": self.priority, "score": self.score, "factors": self.factors, "engine": self.engine}


def priority_for_score(score: int) -> str:
    t = triage_rules()["thresholds"]
    if score >= t["P1"]:
        return "P1"
    if score >= t["P2"]:
        return "P2"
    return "P3"


def triage(inp: TriageInput) -> TriageResult:
    rules = triage_rules()
    factors_by_code = {f["code"]: f for f in rules["factors"]}
    factors: list[dict[str, Any]] = []
    applied: set[str] = set()

    def add(code: str, points: int, label: str | None = None) -> None:
        f = factors_by_code.get(code)
        if not f or code in applied or points == 0:
            return
        applied.add(code)
        factors.append({"code": code, "label": label or f["label"], "points": int(points)})

    for code in rules["typeFactors"].get(inp.type, []):
        add(code, factors_by_code[code]["weight"])
    if inp.is_sos:
        add("SOS", factors_by_code["SOS"]["weight"])
    if inp.trapped:
        add("TRAPPED", factors_by_code["TRAPPED"]["weight"])
    if inp.critical_medical:
        add("CRITICAL_INJURY", factors_by_code["CRITICAL_INJURY"]["weight"])
    injured = max(0, int(inp.injured or 0))
    if injured > 0:
        f = factors_by_code["INJURED"]
        add("INJURED", f["weight"] + min(injured - 1, f.get("maxUnits", 0)) * f.get("perUnit", 0), f"{injured} injured")
    people = max(0, int(inp.people_affected or 0))
    if people > 0:
        f = factors_by_code["PEOPLE_AFFECTED"]
        add(
            "PEOPLE_AFFECTED",
            f["weight"] + min(people, f.get("maxUnits", 0)) * f.get("perUnit", 0),
            f"{people} people affected",
        )
    if inp.hazard_severity:
        f = factors_by_code["IN_HAZARD_ZONE"]
        bonus = f.get("severityBonus", {}).get(inp.hazard_severity, 0)
        label = f"inside {inp.hazard_severity.lower()} hazard zone" + (
            f" ({inp.hazard_name})" if inp.hazard_name else ""
        )
        add("IN_HAZARD_ZONE", f["weight"] + bonus, label)
    if inp.vulnerable:
        add("VULNERABLE", factors_by_code["VULNERABLE"]["weight"])
    if inp.isolated:
        add("ISOLATED", factors_by_code["ISOLATED"]["weight"])
    if inp.reported_at is not None:
        now = inp.now or utcnow()
        age_min = (now - inp.reported_at).total_seconds() / 60
        if age_min <= 15:
            add("FRESH", factors_by_code["FRESH"]["weight"])
        elif age_min > 360 and inp.verification == "UNVERIFIED":
            add("STALE", factors_by_code["STALE"]["weight"])
    score = sum(f["points"] for f in factors)
    factors.sort(key=lambda f: -f["points"])
    return TriageResult(priority_for_score(score), score, factors, rules["version"])


def explain(result: dict[str, Any] | TriageResult, limit: int = 5) -> list[str]:
    factors = result.factors if isinstance(result, TriageResult) else result.get("factors", [])
    return [f"+ {f['label']}" for f in factors if f["points"] > 0][:limit]
