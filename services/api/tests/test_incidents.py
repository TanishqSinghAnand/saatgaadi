from __future__ import annotations

from fastapi.testclient import TestClient

from app.services.ai_service import rules_extract
from app.services.triage_service import TriageInput, triage
from tests.conftest import auth


def test_rule_extraction_reference_sentence() -> None:
    r = rules_extract(
        "I am near Sector 43, water is inside the basement and four people are trapped; one person is badly injured."
    )
    assert r["type"] == "PERSON_TRAPPED"
    assert "FLOOD" in r["secondaryTypes"]
    assert r["peopleAffected"] == 4
    assert r["injured"] == 1
    assert r["criticalMedical"] is True
    assert r["suggestedPriority"] == "P1"
    assert r["locationHint"] == "Sector 43"


def test_rule_extraction_hindi_punjabi() -> None:
    assert rules_extract("सेक्टर 26 में बाढ़, चार लोग फंसे हैं")["peopleAffected"] == 4
    assert rules_extract("ਹੜ੍ਹ ਆ ਗਿਆ, ਪੰਜ ਲੋਕ ਫਸੇ ਹੋਏ ਹਨ")["type"] == "PERSON_TRAPPED"


def test_triage_is_explainable_and_deterministic() -> None:
    inp = TriageInput(
        type="PERSON_TRAPPED",
        is_sos=True,
        people_affected=4,
        injured=1,
        critical_medical=True,
        trapped=True,
        hazard_severity="SEVERE",
    )
    a, b = triage(inp), triage(inp)
    assert a.priority == "P1"
    assert a.as_dict() == b.as_dict()
    codes = {f["code"] for f in a.factors}
    assert {"CRITICAL_INJURY", "TRAPPED", "SOS", "IN_HAZARD_ZONE"} <= codes
    assert triage(TriageInput(type="POWER_OUTAGE")).priority == "P3"


def test_create_incident_in_flood_zone_is_triaged_p1(client: TestClient, tokens: dict[str, str], reset: None) -> None:
    r = client.post(
        "/api/v1/incidents",
        headers=auth(tokens, "citizen"),
        json={
            "type": "OTHER",
            "lat": 30.6895,
            "lng": 76.8125,
            "description": "5 people trapped on the roof, one child badly injured",
            "clientId": "test-create-1",
        },
    )
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["decision"] == "NEW_INCIDENT"
    # citizens get the privacy-safe view
    assert "priorityFactors" not in body["incident"]
    inc = client.get(f"/api/v1/incidents/{body['incident']['id']}", headers=auth(tokens, "command")).json()["incident"]
    assert inc["type"] == "PERSON_TRAPPED"
    assert inc["priority"] == "P1"
    assert inc["inHazardZone"] == "HZ-SUKHNA-CHOE"
    assert inc["peopleAffected"] == 5
    assert any(f["code"] == "IN_HAZARD_ZONE" for f in inc["priorityFactors"])
    # idempotent retry with the same client id
    again = client.post(
        "/api/v1/incidents",
        headers=auth(tokens, "citizen"),
        json={"type": "OTHER", "lat": 30.6895, "lng": 76.8125, "description": "x", "clientId": "test-create-1"},
    )
    assert again.json()["decision"] == "DUPLICATE"


def test_duplicate_reports_cluster_and_far_reports_do_not(
    client: TestClient, tokens: dict[str, str], reset: None
) -> None:
    h = auth(tokens, "citizen")
    a = client.post(
        "/api/v1/incidents",
        headers=h,
        json={"type": "FIRE", "lat": 30.7401, "lng": 76.7826, "description": "fire in a shop near sector 17 plaza"},
    ).json()
    b = client.post(
        "/api/v1/incidents",
        headers=h,
        json={
            "type": "FIRE",
            "lat": 30.7405,
            "lng": 76.7830,
            "description": "shop on fire sector 17, smoke everywhere",
        },
    ).json()
    c = client.post(
        "/api/v1/incidents",
        headers=h,
        json={"type": "FIRE", "lat": 30.7600, "lng": 76.7680, "description": "fire near panjab university"},
    ).json()
    assert b["decision"] == "MERGED" and b["incident"]["id"] == a["incident"]["id"]
    assert c["decision"] == "NEW_INCIDENT"
    detail = client.get(f"/api/v1/incidents/{a['incident']['id']}", headers=auth(tokens, "command")).json()
    assert detail["incident"]["reportCount"] == 2
    # the same person reporting twice is not corroboration
    assert detail["incident"]["verificationStatus"] == "UNVERIFIED"
    client.post(
        "/api/v1/incidents",
        headers=auth(tokens, "citizen2"),
        json={"type": "FIRE", "lat": 30.7402, "lng": 76.7827, "description": "big fire at a shop in sector 17"},
    )
    detail = client.get(f"/api/v1/incidents/{a['incident']['id']}", headers=auth(tokens, "command")).json()
    assert detail["incident"]["verificationStatus"] == "CORROBORATED"
    assert len(detail["reports"]) == 3  # originals preserved under the cluster
    assert {d["decision"] for d in detail["clusterDecisions"]} == {"NEW_INCIDENT", "MERGED"}


def test_conflicting_road_reports_are_preserved(client: TestClient, tokens: dict[str, str]) -> None:
    items = client.get("/api/v1/incidents?status=all&limit=100", headers=auth(tokens, "command")).json()["items"]
    purv = next(i for i in items if i["title"].startswith("Purv Marg"))
    assert purv["verificationStatus"] == "DISPUTED"
    assert purv["badge"] == "CONFLICTING"
    assert purv["conflict"]["claims"] == {"BLOCKED": 7, "OPEN": 2}
    assert purv["conflict"]["recommendation"] == "TREAT AS BLOCKED UNTIL VERIFIED"
    closures = {c["id"]: c for c in client.get("/api/v1/road-closures", headers=auth(tokens, "citizen")).json()}
    assert closures["RC-PURV"]["status"] == "UNCERTAIN"
    assert closures["RC-PURV"]["effectiveStatus"] == "BLOCKED"  # safety first for routing


def test_responder_verification_resolves_conflict(client: TestClient, tokens: dict[str, str], reset: None) -> None:
    items = client.get("/api/v1/incidents?limit=100", headers=auth(tokens, "command")).json()["items"]
    purv = next(i for i in items if i["title"].startswith("Purv Marg"))
    r = client.post(
        f"/api/v1/incidents/{purv['id']}/verify",
        headers=auth(tokens, "responder"),
        json={"verdict": "CONFIRMED", "roadStatus": "OPEN", "note": "water receded, crossed safely"},
    )
    assert r.status_code == 200, r.text
    inc = r.json()
    assert inc["verificationStatus"] == "RESPONDER_VERIFIED"
    assert inc["conflict"]["claims"]["BLOCKED"] == 7  # evidence never overwritten
    closures = {c["id"]: c for c in client.get("/api/v1/road-closures", headers=auth(tokens, "command")).json()}
    assert closures["RC-PURV"]["status"] == "OPEN"


def test_confirm_priority_and_optimistic_concurrency(client: TestClient, tokens: dict[str, str], reset: None) -> None:
    cmd = auth(tokens, "command")
    inc = client.get("/api/v1/incidents?priority=P2&limit=1", headers=cmd).json()["items"][0]
    r = client.post(
        f"/api/v1/incidents/{inc['id']}/confirm-priority",
        headers=cmd,
        json={"priority": "P1", "reason": "hospital access cut"},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["priority"] == "P1" and body["priorityConfirmed"] is True
    stale = client.patch(f"/api/v1/incidents/{inc['id']}", headers=cmd, json={"title": "renamed", "baseVersion": 1})
    assert stale.status_code == 409
    assert stale.json()["detail"]["code"] == "VERSION_CONFLICT"
    ok = client.patch(
        f"/api/v1/incidents/{inc['id']}", headers=cmd, json={"title": "renamed", "baseVersion": body["version"]}
    )
    assert ok.status_code == 200 and ok.json()["title"] == "renamed"
    tl = client.get(f"/api/v1/incidents/{inc['id']}/timeline", headers=cmd).json()
    assert "PRIORITY_CONFIRMED" in {e["type"] for e in tl}


def test_citizen_list_is_privacy_safe(client: TestClient, tokens: dict[str, str]) -> None:
    items = client.get("/api/v1/incidents", headers=auth(tokens, "citizen")).json()["items"]
    assert items
    for i in items:
        assert "priorityFactors" not in i and "description" not in i
        assert round(i["lat"], 3) == i["lat"]  # coarse location only
