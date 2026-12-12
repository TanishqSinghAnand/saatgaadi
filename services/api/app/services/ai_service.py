"""AI decision-support layer with a deterministic fallback.

AI is never on the critical path: every capability has a rule-based implementation
that always works offline. When AI_PROVIDER=anthropic and AI_API_KEY is set, Claude
is used for extraction, summaries and translation; any error, timeout or refusal
falls back to the rules and the result says which engine produced it. Outputs are
suggestions for an operator to confirm, never automatic decisions.

Capabilities: extract (text -> structured incident), summarize (situation summary for
operators), translate (en / hi / pa). Duplicate detection is deterministic and lives in
clustering_service.
"""

from __future__ import annotations

import json
import logging
import re
import unicodedata
from typing import Any, Protocol

from app.core.config import get_settings
from app.core.logging import log_event
from app.core.timeutil import utcnow
from app.services.geo import lexicon
from app.services.triage_service import TriageInput, triage

log = logging.getLogger("disasteros.ai")

INCIDENT_TYPES = [
    "FLOOD",
    "FLOODED_ROAD",
    "FIRE",
    "ROAD_BLOCKAGE",
    "BUILDING_COLLAPSE",
    "PERSON_TRAPPED",
    "MEDICAL_EMERGENCY",
    "LANDSLIDE",
    "MISSING_PERSON",
    "INFRASTRUCTURE_DAMAGE",
    "POWER_OUTAGE",
    "WATER_SHORTAGE",
    "FOOD_SHORTAGE",
    "OTHER",
]


# ============================================================== rule engine (port of shared/nlp)
def detect_language(text: str) -> str:
    if re.search(r"[਀-੿]", text):
        return "pa"
    if re.search(r"[ऀ-ॿ]", text):
        return "hi"
    return "en"


def normalize_text(text: str) -> str:
    t = text.lower()
    for k, v in lexicon()["digits"].items():
        t = t.replace(k, v)
    t = t.replace("’", "'").replace("`", "'")
    t = "".join(c if unicodedata.category(c)[0] in "LMN" or c in "'-" or c.isspace() else " " for c in t)
    return re.sub(r"\s+", " ", t).strip()


def _has_any(t: str, words: list[str]) -> str | None:
    return next((w for w in words if w.lower() in t), None)


def _token_value(tok: str | None) -> int | None:
    if tok is None:
        return None
    if re.fullmatch(r"\d{1,4}", tok):
        return int(tok)
    val = lexicon()["numbers"].get(tok)
    return int(val) if val is not None else None


def _count_near(tokens: list[str], anchors: list[str], window: int = 3) -> tuple[int, str] | None:
    best: tuple[int, str] | None = None
    single = [a.lower() for a in anchors if " " not in a]
    for i, tok in enumerate(tokens):
        if not any(tok.startswith(a) for a in single):
            continue
        for k in range(1, window + 1):
            if i - k < 0:
                break
            v = _token_value(tokens[i - k])
            if v is not None:
                if best is None or v > best[0]:
                    best = (v, " ".join(tokens[i - k : i + 1]))
                break
    return best


def rules_extract(text: str, is_sos: bool = False, hazard_severity: str | None = None) -> dict[str, Any]:
    lx = lexicon()
    language = detect_language(text)
    t = normalize_text(text)
    tokens = t.split(" ")
    reasons: list[str] = []
    matched: list[str] = []
    for typ in lx["typePriority"]:
        cue = _has_any(t, lx["types"].get(typ, []))
        if cue:
            matched.append(typ)
            reasons.append(f'"{cue}" -> {typ}')
    primary = matched[0] if matched else "OTHER"

    people = _count_near(tokens, [*lx["people"], "family", "families"], 3)
    people_affected = people[0] if people else None
    fam = re.search(r"family of (\w+)", t)
    if fam:
        v = _token_value(fam.group(1))
        if v is not None and v > (people_affected or 0):
            people_affected = v
    if people:
        reasons.append(f'"{people[1]}" -> {people[0]} people')

    injured = None
    injured_cue = _has_any(t, lx["injured"])
    if injured_cue:
        near = _count_near(tokens, lx["injured"], 4)
        injured = near[0] if near else 1
        reasons.append(f'"{injured_cue}" -> {injured} injured')
    critical_cue = _has_any(t, lx["critical"])
    if critical_cue:
        reasons.append(f'"{critical_cue}" -> critical medical')
    vulnerable_cue = _has_any(t, lx["vulnerable"])
    if vulnerable_cue:
        reasons.append(f'"{vulnerable_cue}" -> vulnerable person')
    isolated_cue = _has_any(t, lx["isolated"])
    if isolated_cue:
        reasons.append(f'"{isolated_cue}" -> isolated')

    road_claim = None
    road_related = primary in ("FLOODED_ROAD", "ROAD_BLOCKAGE") or re.search(
        r"\b(road|marg|path|bridge|underpass|sadak|rasta|highway|nh\d*)\b", t
    )
    if road_related:
        open_cue = _has_any(t, lx["roadOpen"])
        blocked_cue = _has_any(t, lx["roadBlocked"])
        if open_cue and not re.search(r"still blocked|not open", t):
            road_claim = "OPEN"
        elif blocked_cue or primary == "FLOODED_ROAD":
            road_claim = "BLOCKED"
        if road_claim:
            reasons.append(f"road reported {road_claim}")

    sector = re.search(r"(?:sector|sec|सेक्टर|ਸੈਕਟਰ)\s*-?\s*(\d{1,3}\s?[a-z]?)\b", t)
    location_hint = f"Sector {sector.group(1).replace(' ', '').upper()}" if sector else None
    trapped = "PERSON_TRAPPED" in matched
    tri = triage(
        TriageInput(
            type=primary,
            is_sos=is_sos,
            people_affected=people_affected or 0,
            injured=injured or 0,
            critical_medical=bool(critical_cue),
            trapped=trapped,
            vulnerable=bool(vulnerable_cue),
            isolated=bool(isolated_cue),
            hazard_severity=hazard_severity,
            reported_at=utcnow(),
        )
    )
    confidence = min(0.9, 0.2 if primary == "OTHER" else 0.4 + 0.1 * len(reasons))
    return {
        "engine": f"rules:{lx['version']}",
        "type": primary,
        "secondaryTypes": matched[1:],
        "peopleAffected": people_affected,
        "injured": injured,
        "criticalMedical": bool(critical_cue),
        "trapped": trapped,
        "vulnerable": bool(vulnerable_cue),
        "isolated": bool(isolated_cue),
        "roadClaim": road_claim,
        "locationHint": location_hint,
        "language": language,
        "suggestedPriority": tri.priority,
        "reasons": reasons,
        "confidence": round(confidence, 2),
    }


def dictionary_translate(text: str, target: str) -> dict[str, Any]:
    table = {k: v for k, v in lexicon()["translations"].get(target, {}).items() if k != "note"}
    out = text
    replaced = 0
    for src in sorted(table, key=len, reverse=True):
        pattern = re.compile(re.escape(src), re.IGNORECASE)
        matches = pattern.findall(out)
        if matches:
            replaced += sum(len(m) for m in matches)
            out = pattern.sub(table[src], out)
    coverage = min(1.0, replaced / len(text)) if text else 0.0
    return {"text": out, "engine": "dictionary-v1", "coverage": round(coverage, 2), "target": target}


def template_summary(facts: dict[str, Any]) -> str:
    lines = [
        f"{facts['openIncidents']} open incidents: {facts['p1']} P1, {facts['p2']} P2, {facts['p3']} P3 "
        f"({facts['unverified']} unverified, {facts['stale']} stale).",
    ]
    if facts.get("topIncidents"):
        top = facts["topIncidents"][0]
        lines.append(
            f"Most urgent: {top['id']} {top['type'].replace('_', ' ').lower()} at {top['area'] or 'unknown area'} "
            f"- {', '.join(top['reasons'][:3]) or 'no factors'}; {top['assigned']} unit(s) assigned."
        )
    unassigned = facts.get("unassignedP1", 0)
    if unassigned:
        lines.append(f"{unassigned} P1 incident(s) have no resources assigned.")
    if facts.get("gaps"):
        lines.append("High response gaps: " + ", ".join(g["area"] for g in facts["gaps"][:3]) + ".")
    if facts.get("closures"):
        lines.append("Roads to avoid: " + ", ".join(facts["closures"][:4]) + ".")
    lines.append(
        f"Shelters {facts['shelterOccupancyPct']}% occupied"
        + (
            f"; near capacity: {', '.join(facts['sheltersNearCapacity'][:3])}."
            if facts.get("sheltersNearCapacity")
            else "."
        )
    )
    lines.append(
        f"Resources available: {facts['resourcesAvailable']}; field network {facts['network']}"
        + (f", {facts['queued']} packets queued in the field." if facts.get("queued") else ".")
    )
    return " ".join(lines)


# ============================================================== providers
class AIProvider(Protocol):
    name: str

    def extract(self, text: str, context: dict[str, Any]) -> dict[str, Any]: ...

    def summarize(self, facts: dict[str, Any]) -> str: ...

    def translate(self, text: str, target: str) -> str: ...


_EXTRACTION_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "type": {"type": "string", "enum": INCIDENT_TYPES},
        "secondaryTypes": {"type": "array", "items": {"type": "string", "enum": INCIDENT_TYPES}},
        "peopleAffected": {"type": ["integer", "null"]},
        "injured": {"type": ["integer", "null"]},
        "criticalMedical": {"type": "boolean"},
        "trapped": {"type": "boolean"},
        "vulnerable": {"type": "boolean"},
        "isolated": {"type": "boolean"},
        "roadClaim": {"type": ["string", "null"], "enum": ["BLOCKED", "OPEN", None]},
        "locationHint": {"type": ["string", "null"]},
        "language": {"type": "string", "enum": ["en", "hi", "pa", "other"]},
        "reasons": {"type": "array", "items": {"type": "string"}},
        "confidence": {"type": "number"},
    },
    "required": [
        "type",
        "secondaryTypes",
        "peopleAffected",
        "injured",
        "criticalMedical",
        "trapped",
        "vulnerable",
        "isolated",
        "roadClaim",
        "locationHint",
        "language",
        "reasons",
        "confidence",
    ],
    "additionalProperties": False,
}

_SYSTEM_EXTRACT = (
    "You convert disaster reports from citizens and responders in Chandigarh, Mohali and Panchkula into structured "
    "incident fields for an emergency command centre. Reports may be in English, Hindi, Punjabi or romanised "
    "Hindi/Punjabi. Only state what the report says: use null when a count is not given, never guess numbers. "
    "reasons: short quotes or paraphrases of the words that justify each field. confidence: 0-1, how clearly the "
    "report supports the classification."
)


class AnthropicProvider:
    """Claude via the official Anthropic SDK (optional dependency: `pip install anthropic`)."""

    name = "anthropic"

    def __init__(self, api_key: str, model: str | None, timeout_s: float) -> None:
        import anthropic  # imported lazily so the API runs without the package

        self._anthropic = anthropic
        self.model = model or "claude-opus-5-5"
        # Fail fast: emergency flows must not wait on a slow model; the rule engine is the fallback.
        self.client = anthropic.Anthropic(api_key=api_key, timeout=timeout_s, max_retries=0)

    def _call(self, system: str, user: str, max_tokens: int, schema: dict[str, Any] | None) -> str:
        output_config: dict[str, Any] = {"effort": "low"}
        if schema:
            output_config["format"] = {"type": "json_schema", "schema": schema}
        response = self.client.beta.messages.create(  # type: ignore[call-overload]
            model=self.model,
            max_tokens=max_tokens,
            system=system,
            messages=[{"role": "user", "content": user}],
            output_config=output_config,  # type: ignore[arg-type]
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
        if response.stop_reason == "refusal":
            raise RuntimeError("model declined the request")
        if response.stop_reason == "max_tokens":
            raise RuntimeError("model output truncated")
        text = next((b.text for b in response.content if b.type == "text"), None)
        if text is None:
            raise RuntimeError("model returned no text")
        return text

    def extract(self, text: str, context: dict[str, Any]) -> dict[str, Any]:
        user = f"Report:\n{text}\n\nContext (may be empty): {json.dumps(context, ensure_ascii=False)}"
        raw = self._call(_SYSTEM_EXTRACT, user, 4096, _EXTRACTION_SCHEMA)
        return dict(json.loads(raw))

    def summarize(self, facts: dict[str, Any]) -> str:
        system = (
            "You write situation summaries for emergency command-centre operators. Use only the facts provided. "
            "At most 5 short sentences, most urgent first, no markdown. Mention unassigned P1 incidents and roads to "
            "avoid when present."
        )
        return self._call(system, json.dumps(facts, ensure_ascii=False), 2048, None).strip()

    def translate(self, text: str, target: str) -> str:
        names = {"en": "English", "hi": "Hindi (Devanagari script)", "pa": "Punjabi (Gurmukhi script)"}
        system = (
            f"Translate the user's text into {names.get(target, target)} for people in an emergency. Keep it simple and "
            "keep place names, road names, numbers and IDs unchanged. Reply with the translation only."
        )
        return self._call(system, text, 2048, None).strip()


# ============================================================== facade
class AIService:
    def __init__(self) -> None:
        self.provider: AIProvider | None = None
        s = get_settings()
        if s.ai_provider == "anthropic" and s.ai_api_key:
            try:
                self.provider = AnthropicProvider(s.ai_api_key, s.ai_model, s.ai_timeout_s)
            except ImportError:
                log_event(
                    log,
                    "AI_PROVIDER=anthropic but the 'anthropic' package is not installed; using rules",
                    logging.WARNING,
                )

    @property
    def status(self) -> dict[str, Any]:
        return {
            "provider": self.provider.name if self.provider else "rules",
            "model": getattr(self.provider, "model", None),
            "fallback": "rules",
        }

    def extract(self, text: str, is_sos: bool = False, hazard_severity: str | None = None) -> dict[str, Any]:
        rules = rules_extract(text, is_sos=is_sos, hazard_severity=hazard_severity)
        if not self.provider or not text.strip():
            return rules
        try:
            ai = self.provider.extract(text, {"isSos": is_sos, "hazardSeverity": hazard_severity})
            if ai.get("type") not in INCIDENT_TYPES:
                raise ValueError("invalid type from model")
            tri = triage(
                TriageInput(
                    type=ai["type"],
                    is_sos=is_sos,
                    people_affected=ai.get("peopleAffected") or 0,
                    injured=ai.get("injured") or 0,
                    critical_medical=bool(ai.get("criticalMedical")),
                    trapped=bool(ai.get("trapped")),
                    vulnerable=bool(ai.get("vulnerable")),
                    isolated=bool(ai.get("isolated")),
                    hazard_severity=hazard_severity,
                    reported_at=utcnow(),
                )
            )
            # Priority always comes from the deterministic triage rules, never from the model.
            return {
                **ai,
                "engine": f"llm:{self.provider.name}:{getattr(self.provider, 'model', '')}",
                "suggestedPriority": tri.priority,
            }
        except Exception as exc:
            log_event(log, "AI extraction failed; using rules", logging.WARNING, error=type(exc).__name__)
            return {**rules, "fallbackReason": type(exc).__name__}

    def summarize(self, facts: dict[str, Any]) -> dict[str, Any]:
        text = template_summary(facts)
        if self.provider:
            try:
                return {"text": self.provider.summarize(facts), "engine": f"llm:{self.provider.name}", "facts": facts}
            except Exception as exc:
                log_event(log, "AI summary failed; using template", logging.WARNING, error=type(exc).__name__)
        return {"text": text, "engine": "template-v1", "facts": facts}

    def translate(self, text: str, target: str) -> dict[str, Any]:
        if target not in ("en", "hi", "pa"):
            raise ValueError("unsupported language")
        if self.provider:
            try:
                return {
                    "text": self.provider.translate(text, target),
                    "engine": f"llm:{self.provider.name}",
                    "target": target,
                    "coverage": 1.0,
                }
            except Exception as exc:
                log_event(log, "AI translation failed; using dictionary", logging.WARNING, error=type(exc).__name__)
        return dictionary_translate(text, target)


_service: AIService | None = None
_rules_only_depth = 0


class _RulesOnlyService(AIService):
    def __init__(self) -> None:
        self.provider = None


_RULES_ONLY = _RulesOnlyService()


def get_ai() -> AIService:
    global _service
    if _rules_only_depth:
        return _RULES_ONLY
    if _service is None:
        _service = AIService()
    return _service


class rules_only:
    """Force the deterministic engine (seeding and simulated load must never call a paid API)."""

    def __enter__(self) -> None:
        global _rules_only_depth
        _rules_only_depth += 1

    def __exit__(self, *exc: object) -> None:
        global _rules_only_depth
        _rules_only_depth -= 1


def reset_ai() -> None:
    global _service
    _service = None
