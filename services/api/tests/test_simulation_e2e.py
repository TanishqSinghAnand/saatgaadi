"""Failure simulator, virtual mesh storyline, alerts, privacy, media, and the acceptance scenario."""

from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import auth, make_packet, relay

CAP_SAMPLE = """<?xml version="1.0" encoding="UTF-8"?>
<alert xmlns="urn:oasis:names:tc:emergency:cap:1.2">
  <identifier>TEST-CAP-001</identifier><sender>test@example.org</sender><sent>2026-09-30T08:00:00+05:30</sent>
  <status>Actual</status><msgType>Alert</msgType><scope>Public</scope>
  <info><category>Met</category><event>Flash Flood</event><urgency>Immediate</urgency><severity>Severe</severity>
    <certainty>Observed</certainty><senderName>Test Authority</senderName><headline>Flash flood warning (test)</headline>
    <description>Test description</description><instruction>Move to higher ground</instruction>
    <area><areaDesc>Test area</areaDesc><polygon>30.69,76.80 30.69,76.83 30.72,76.83 30.72,76.80 30.69,76.80</polygon></area>
  </info>
</alert>"""


def test_offline_simulation_really_blocks_mobile_clients(
    client: TestClient, tokens: dict[str, str], reset: None
) -> None:
    cmd = auth(tokens, "command")
    mobile = auth(tokens, "citizen", **{"X-Client": "mobile"})
    assert client.get("/api/v1/shelters", headers=mobile).status_code == 200
    assert (
        client.post(
            "/api/v1/simulation/network", headers=cmd, json={"state": "OFFLINE", "gatewayAvailable": False}
        ).status_code
        == 200
    )
    r = client.get("/api/v1/shelters", headers=mobile)
    assert r.status_code == 503 and r.json()["detail"]["code"] == "SIMULATED_OUTAGE"
    # the command centre keeps its own backhaul
    assert client.get("/api/v1/metrics", headers=cmd).json()["network"]["state"] == "OFFLINE"
    client.post("/api/v1/simulation/network", headers=cmd, json={"state": "OFFLINE", "gatewayAvailable": True})
    assert client.get("/api/v1/shelters", headers={**mobile, "X-Gateway": "1"}).status_code == 200  # gateway device
    assert client.get("/api/v1/shelters", headers=mobile).status_code == 503
    client.post("/api/v1/simulation/network", headers=cmd, json={"state": "ONLINE"})
    assert client.get("/api/v1/shelters", headers=mobile).status_code == 200
    assert client.get("/api/v1/metrics", headers=cmd).json()["network"]["offlineSeconds"] >= 0


def test_storyline_relays_sos_through_the_mesh(client: TestClient, tokens: dict[str, str], reset: None) -> None:
    cmd = auth(tokens, "command")
    for _ in range(9):
        client.post("/api/v1/simulation/advance", headers=cmd)
    st = client.get("/api/v1/simulation/state", headers=cmd).json()
    sos = next(p for p in st["packets"] if p["type"] == "SOS")
    assert sos["status"] == "RELAYING" and sos["maxHops"] == 3  # A -> B -> C -> gateway, still no backhaul
    assert client.get("/api/v1/metrics", headers=cmd).json()["messages"]["queuedInField"] >= 1
    for _ in range(5):
        out = client.post("/api/v1/simulation/advance", headers=cmd).json()
    assert out["done"] is True
    st = client.get("/api/v1/simulation/state", headers=cmd).json()
    sos = next(p for p in st["packets"] if p["type"] == "SOS")
    assert sos["deliveredBy"] == "SIM-GW" and sos["deliveredHops"] == 3
    assert sos["originAcked"] is True  # the ACK travelled back through the mesh
    inc = client.get(f"/api/v1/incidents/{sos['incidentId']}", headers=cmd).json()
    assert inc["incident"]["priority"] == "P1"
    assert inc["incident"]["reportCount"] == 2  # merged with the neighbour's "people trapped" report
    m = client.get("/api/v1/metrics", headers=cmd).json()
    assert m["messages"]["relayed"] >= 1 and m["messages"]["averageRelayHops"] >= 3
    assert m["messages"]["duplicatePacketsDropped"] >= 1  # copies uploaded again after the network came back


def test_alert_to_action_and_cap_import(client: TestClient, tokens: dict[str, str], reset: None) -> None:
    cmd = auth(tokens, "command")
    r = client.post("/api/v1/alerts/flood-warning-template", headers=cmd)
    assert r.status_code == 201
    alert = r.json()
    assert alert["translations"]["hi"]["title"] and alert["recommendedShelterId"]
    actions = client.get(
        "/api/v1/alerts/for-location",
        headers=auth(tokens, "citizen"),
        params={"lat": 30.699, "lng": 76.8148, "people": 4},
    ).json()
    flood = next(a for a in actions if a["alert"]["id"] == "ALT-FLOOD-SUKHNA")
    assert flood["inside"] is True
    assert flood["action"]["moveTo"]["id"] not in ("SH-03", "SH-04", "SH-07")
    assert "Madhya Marg" in flood["action"]["avoidRoads"]
    advisory = next(a for a in actions if a["alert"]["severity"] == "MODERATE")
    assert advisory["action"]["moveTo"] is not None or advisory["action"]["message"]
    imported = client.post(
        "/api/v1/alerts/import-cap", headers={**cmd, "Content-Type": "application/xml"}, content=CAP_SAMPLE
    )
    assert imported.status_code == 200, imported.text
    a = imported.json()[0]
    assert a["title"] == "Flash flood warning (test)" and a["severity"] == "SEVERE" and a["isSimulated"] is False
    bad = client.post(
        "/api/v1/alerts/import-cap",
        headers={**cmd, "Content-Type": "application/xml"},
        content='<!DOCTYPE x [<!ENTITY a "b">]><x/>',
    )
    assert bad.status_code == 422


def test_missing_person_privacy_and_family(client: TestClient, tokens: dict[str, str]) -> None:
    public = client.get("/api/v1/missing-persons", headers=auth(tokens, "citizen2")).json()
    mp1 = next(m for m in public if m["id"] == "MP-001")  # reported by citizen, not citizen2
    assert mp1["restricted"] is True and mp1["contact"] is None and mp1["lastKnownLat"] is None
    full = client.get("/api/v1/missing-persons/MP-001", headers=auth(tokens, "responder")).json()
    assert full["contact"] and full["lastKnownLat"] and full["sightings"]
    own = client.get("/api/v1/missing-persons/MP-001", headers=auth(tokens, "citizen")).json()
    assert own["restricted"] is False  # the reporter sees their own case
    fam = client.get("/api/v1/family", headers=auth(tokens, "citizen")).json()
    sister = fam[0]
    assert sister["accepted"] is True and sister["status"] == "SAFE"
    assert sister["area"] and "lat" not in sister  # area only, never coordinates


def test_media_upload_validation(client: TestClient, tokens: dict[str, str]) -> None:
    h = auth(tokens, "citizen")
    png = b"\x89PNG\r\n\x1a\n" + b"0" * 100
    ok = client.post("/api/v1/media", headers=h, files={"file": ("photo.png", png, "image/png")})
    assert ok.status_code == 201, ok.text
    assert client.get(f"/api/v1/media/{ok.json()['id']}", headers=h).content == png
    assert (
        client.post(
            "/api/v1/media", headers=h, files={"file": ("evil.exe", b"MZ", "application/octet-stream")}
        ).status_code
        == 415
    )
    assert (
        client.post("/api/v1/media", headers=h, files={"file": ("fake.png", b"not a png", "image/png")}).status_code
        == 415
    )
    assert client.post("/api/v1/media", headers=h, files={"file": ("x.jpg", png, "image/png")}).status_code == 415
    assert client.get("/api/v1/media/..%2F..%2Fetc", headers=h).status_code == 404


def test_acceptance_scenario_end_to_end(client: TestClient, tokens: dict[str, str], reset: None) -> None:
    """The PS acceptance flow: alert -> offline SOS -> relay -> reconnect -> cluster -> P1 -> dispatch -> resolve."""
    cmd, rsp = auth(tokens, "command"), auth(tokens, "responder")
    citizen = auth(tokens, "citizen", **{"X-Client": "mobile"})
    # 1-3 official-style alert, citizen sees the affected area and the action
    client.post("/api/v1/alerts/flood-warning-template", headers=cmd)
    acts = client.get(
        "/api/v1/alerts/for-location", headers=citizen, params={"lat": 30.699, "lng": 76.8148, "people": 4}
    ).json()
    assert any(a["inside"] and a["action"]["moveTo"] for a in acts)
    # a neighbour already reported trapped people (online)
    neighbour = make_packet(
        "INCIDENT_REPORT",
        "phone-neighbour",
        {"type": "PERSON_TRAPPED", "description": "people trapped in a house in daria", "people": 3},
    )
    client.post("/api/v1/sync/push", headers=auth(tokens, "citizen2"), json={"packets": [neighbour]})
    # 4 internet goes down: the citizen's phone cannot reach the API
    client.post("/api/v1/simulation/network", headers=cmd, json={"state": "OFFLINE", "gatewayAvailable": False})
    key = client.post(
        "/api/v1/devices/register", headers=auth(tokens, "citizen"), json={"deviceId": "citizen-A-phone"}
    ).json()["packetKey"]
    sos = make_packet(
        "SOS",
        "citizen-A-phone",
        {
            "emergencyType": "TRAPPED",
            "people": 4,
            "injured": 1,
            "critical": True,
            "description": "Water inside, four trapped, one badly injured",
        },
        user_id="usr-citizen",
        device_key=key,
    )
    assert (
        client.post("/api/v1/sync/push", headers=citizen, json={"packets": [sos]}).status_code == 503
    )  # 6-7 stored locally
    # 8-11 relayed phone -> phone -> gateway; gateway has backhaul
    client.post("/api/v1/simulation/network", headers=cmd, json={"state": "OFFLINE", "gatewayAvailable": True})
    relayed = relay(sos, "phone-B", "gateway-G")
    res = client.post(
        "/api/v1/sync/push",
        headers={**auth(tokens, "citizen2"), "X-Client": "mobile", "X-Gateway": "1"},
        json={"deviceId": "gateway-G", "packets": [relayed]},
    ).json()["results"][0]
    assert res["status"] == "ACCEPTED"
    # duplicate protection: another relay delivers the same SOS
    dup = client.post(
        "/api/v1/sync/push", headers=auth(tokens, "admin"), json={"packets": [relay(sos, "phone-X")]}
    ).json()["results"][0]
    assert dup["status"] == "DUPLICATE" and dup["incidentId"] == res["incidentId"]
    # 12-16 network restored, command receives a clustered P1 incident with reasons
    client.post("/api/v1/simulation/network", headers=cmd, json={"state": "ONLINE"})
    inc = client.get(f"/api/v1/incidents/{res['incidentId']}", headers=cmd).json()
    assert inc["incident"]["priority"] == "P1" and inc["incident"]["reportCount"] == 2 and inc["incident"]["isSos"]
    assert inc["reports"][-1]["originVerified"] is True and inc["reports"][-1]["hopCount"] == 2
    # 17-19 operator confirms, allocation finds resources, dispatch
    client.post(f"/api/v1/incidents/{res['incidentId']}/confirm-priority", headers=cmd, json={"priority": "P1"})
    rec = client.get(f"/api/v1/incidents/{res['incidentId']}/recommendations", headers=cmd).json()
    picks = [n["candidates"][0]["resource"]["id"] for n in rec["needs"] if n["candidates"]]
    assert "RT-07" in picks
    client.post(f"/api/v1/incidents/{res['incidentId']}/assign", headers=cmd, json={"resourceIds": picks})
    # 20-25 responder receives the mission, route avoids blocked roads, goes EN_ROUTE -> ON_SCENE -> RESOLVED
    mission = next(
        m
        for m in client.get("/api/v1/responders/me/missions", headers=rsp).json()
        if m["incidentId"] == res["incidentId"]
    )
    assert mission["route"]["geometry"]
    for st in ("ACCEPTED", "EN_ROUTE", "ON_SCENE", "RESOLVED"):
        assert client.post(
            "/api/v1/responders/status", headers=rsp, json={"assignmentId": mission["id"], "status": st}
        ).json()["applied"]
    # 26-28 command centre updated, metrics + audit reflect the workflow
    final = client.get(f"/api/v1/incidents/{res['incidentId']}", headers=cmd).json()
    assert final["incident"]["status"] == "RESOLVED"
    timeline = [e["type"] for e in final["timeline"]]
    for t in (
        "REPORTED",
        "RELAYED",
        "RECEIVED",
        "TRIAGED",
        "PRIORITY_CONFIRMED",
        "RESOURCE_ASSIGNED",
        "RESPONDER_EN_ROUTE",
        "RESPONDER_ON_SCENE",
        "RESOLVED",
    ):
        assert t in timeline, t
    m = client.get("/api/v1/metrics", headers=cmd).json()
    assert m["messages"]["relayed"] >= 1 and m["messages"]["duplicatePacketsDropped"] >= 1
    assert m["response"]["dispatched"] >= 1 and m["response"]["completed"] >= 1
    assert m["network"]["offlineSeconds"] >= 0
    actions = {a["action"] for a in client.get("/api/v1/audit", headers=cmd).json()}
    assert {"incident.priority_confirmed", "resource.assigned", "assignment.status", "simulation.network"} <= actions


def test_migrations_created_every_table(db: object) -> None:
    from sqlalchemy import inspect

    from app.db.base import Base, engine

    names = set(inspect(engine).get_table_names())
    assert set(Base.metadata.tables) <= names
    assert "alembic_version" in names


def test_official_feed_fetch(client: TestClient, tokens: dict[str, str], reset: None, monkeypatch: object) -> None:
    """ALERT_FEED_URL is fetched only on an operator's request; outcomes are explicit, never silent."""
    import httpx
    import pytest

    from app.core.config import get_settings

    assert isinstance(monkeypatch, pytest.MonkeyPatch)
    cmd = auth(tokens, "command")
    settings = get_settings()
    monkeypatch.setattr(settings, "alert_feed_url", None)
    assert client.post("/api/v1/alerts/fetch-feed", headers=cmd).json()["detail"]["code"] == "FEED_NOT_CONFIGURED"

    monkeypatch.setattr(settings, "alert_feed_url", "https://alerts.example.org/cap.xml")

    def down(*_: object, **__: object) -> httpx.Response:
        raise httpx.ConnectError("no route to host")

    monkeypatch.setattr(httpx, "get", down)
    r = client.post("/api/v1/alerts/fetch-feed", headers=cmd)
    assert r.status_code == 502 and r.json()["detail"]["code"] == "FEED_UNAVAILABLE"

    def feed(url: str, **_: object) -> httpx.Response:
        return httpx.Response(200, text=CAP_SAMPLE, request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx, "get", feed)
    r = client.post("/api/v1/alerts/fetch-feed", headers=cmd)
    assert r.status_code == 200, r.text
    assert len(r.json()) == 1 and r.json()[0]["source"]
    assert client.post("/api/v1/alerts/fetch-feed", headers=auth(tokens, "citizen")).status_code == 403
