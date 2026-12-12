"""Allocation, missions (forward-only lifecycle), routing and evacuation."""

from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import auth, make_packet


def _sos_incident(client: TestClient, tokens: dict[str, str]) -> str:
    p = make_packet(
        "SOS",
        "phone-alloc",
        {
            "emergencyType": "TRAPPED",
            "people": 4,
            "injured": 1,
            "critical": True,
            "description": "4 trapped, one badly injured",
        },
    )
    r = client.post("/api/v1/sync/push", headers=auth(tokens, "citizen"), json={"packets": [p]})
    return str(r.json()["results"][0]["incidentId"])


def test_recommendations_are_explainable_and_hazard_aware(
    client: TestClient, tokens: dict[str, str], reset: None
) -> None:
    inc = _sos_incident(client, tokens)
    rec = client.get(f"/api/v1/incidents/{inc}/recommendations", headers=auth(tokens, "command")).json()
    needs = {n["type"]: n for n in rec["needs"]}
    assert {"BOAT", "RESCUE_TEAM", "AMBULANCE"} <= needs.keys()
    assert needs["AMBULANCE"]["requiredSkills"] == ["ALS"]
    boat = needs["BOAT"]["candidates"][0]
    assert boat["resource"]["id"] == "BOAT-02" and "FLOOD_CERTIFIED" in boat["skillsMatched"]
    rt = needs["RESCUE_TEAM"]["candidates"][0]
    assert rt["resource"]["id"] == "RT-07"
    assert rt["travelMode"] == "road" and rt["etaMin"] > 0
    assert all(c["resource"]["status"] == "AVAILABLE" for n in rec["needs"] for c in n["candidates"])


def test_dispatch_and_forward_only_mission_lifecycle(client: TestClient, tokens: dict[str, str], reset: None) -> None:
    inc = _sos_incident(client, tokens)
    cmd = auth(tokens, "command")
    r = client.post(f"/api/v1/incidents/{inc}/assign", headers=cmd, json={"resourceIds": ["RT-07", "BOAT-02"]})
    assert r.status_code == 200, r.text
    assert r.json()["incident"]["status"] == "ASSIGNED"
    # the resource is no longer available to anyone else
    assert (
        client.post(f"/api/v1/incidents/{inc}/assign", headers=cmd, json={"resourceIds": ["RT-07"]}).status_code == 409
    )

    missions = client.get("/api/v1/responders/me/missions", headers=auth(tokens, "responder")).json()
    m = next(x for x in missions if x["incidentId"] == inc)
    assert m["route"]["distanceM"] > 0 and m["incident"]["priority"] == "P1"
    rsp = auth(tokens, "responder")
    for st in ("ACCEPTED", "EN_ROUTE"):
        out = client.post("/api/v1/responders/status", headers=rsp, json={"assignmentId": m["id"], "status": st})
        assert out.json()["applied"] is True
    assert client.get(f"/api/v1/incidents/{inc}", headers=cmd).json()["incident"]["status"] == "EN_ROUTE"
    # a late, relayed ACCEPTED must not move the mission backwards
    stale = client.post(
        "/api/v1/responders/status", headers=rsp, json={"assignmentId": m["id"], "status": "ACCEPTED"}
    ).json()
    assert stale["applied"] is False and "stale" in stale["reason"]
    # other responders cannot touch this mission
    assert (
        client.post(
            "/api/v1/responders/status",
            headers=auth(tokens, "responder2"),
            json={"assignmentId": m["id"], "status": "ON_SCENE"},
        ).status_code
        == 403
    )
    for st in ("ON_SCENE", "RESOLVED"):
        assert client.post(
            "/api/v1/responders/status", headers=rsp, json={"assignmentId": m["id"], "status": st}
        ).json()["applied"]
    detail = client.get(f"/api/v1/incidents/{inc}", headers=cmd).json()
    assert detail["incident"]["status"] == "RESOLVED"
    types = [e["type"] for e in detail["timeline"]]
    for t in (
        "RESOURCE_ASSIGNED",
        "RESPONDER_ACCEPTED",
        "RESPONDER_EN_ROUTE",
        "RESPONDER_ON_SCENE",
        "RESOLVED",
        "STALE_UPDATE_IGNORED",
    ):
        assert t in types, t
    res = {x["id"]: x for x in client.get("/api/v1/resources", headers=cmd).json()}
    assert res["RT-07"]["status"] == "AVAILABLE" and res["BOAT-02"]["status"] == "AVAILABLE"


def test_route_avoids_closed_road(client: TestClient, tokens: dict[str, str]) -> None:
    r = client.post(
        "/api/v1/routing/route",
        headers=auth(tokens, "responder"),
        json={"fromLat": 30.715, "fromLng": 76.8125, "toLat": 30.7118, "toLng": 76.826},
    )
    body = r.json()
    assert body["found"] is True
    assert body["baseline"]["blockedRoads"] == ["Madhya Marg"]
    assert any(a["name"] == "Madhya Marg" and a["verdict"] == "BLOCKED" for a in body["avoided"])
    assert body["durationS"] >= body["baseline"]["durationS"]


def test_evacuation_excludes_full_and_unsafe_shelters(client: TestClient, tokens: dict[str, str]) -> None:
    plan = client.post(
        "/api/v1/evacuation/plan", headers=auth(tokens, "citizen"), json={"lat": 30.699, "lng": 76.8148, "people": 4}
    ).json()
    reasons = {c["shelter"]["id"]: c["excludedReason"] for c in plan["candidates"]}
    assert reasons["SH-03"] == "Shelter full"
    assert "hazard zone" in reasons["SH-04"]
    assert reasons["SH-07"] == "Only 2 places left (need 4)"
    assert plan["best"]["shelter"]["id"] not in ("SH-03", "SH-04", "SH-07")
    assert plan["originHazard"].startswith("Sukhna Choe")


def test_response_gaps_and_needs(client: TestClient, tokens: dict[str, str]) -> None:
    gaps = client.get("/api/v1/response-gaps", headers=auth(tokens, "command")).json()
    assert gaps and {"level", "peopleAffected", "unitsAvailableWithin5km"} <= gaps[0].keys()
    assert gaps[0]["level"] in ("HIGH", "MODERATE", "COVERED")
    needs = client.get("/api/v1/needs", headers=auth(tokens, "command")).json()
    water = next(i for a in needs["byArea"] for i in a["items"] if i["type"] == "WATER")
    assert water["required"] == 820


def test_simulated_units_skip_missions_resolved_with_a_sibling(
    client: TestClient, tokens: dict[str, str], reset: None, db: object
) -> None:
    """Resolving one simulated mission resolves its siblings; the same tick must not re-advance them."""
    from datetime import timedelta

    from sqlalchemy import select
    from sqlalchemy.orm import Session

    from app.core.timeutil import utcnow
    from app.models import ResourceAssignment
    from app.services import simulation_service

    assert isinstance(db, Session)
    inc_id = _sos_incident(client, tokens)
    crews = client.get("/api/v1/responders", headers=auth(tokens, "command")).json()
    simulated = [c["resourceId"] for c in crews if not c["humanOperated"] and c["status"] == "AVAILABLE"][:2]
    r = client.post(
        f"/api/v1/incidents/{inc_id}/assign", headers=auth(tokens, "command"), json={"resourceIds": simulated}
    )
    assert r.status_code == 200, r.text
    for a in client.get(f"/api/v1/incidents/{inc_id}", headers=auth(tokens, "command")).json()["incident"][
        "assignments"
    ]:
        for status in ("ACCEPTED", "EN_ROUTE", "ON_SCENE"):
            r = client.post(
                "/api/v1/responders/status",
                headers=auth(tokens, "command"),
                json={"assignmentId": a["id"], "status": status},
            )
            assert r.status_code == 200, r.text

    mine = select(ResourceAssignment).where(ResourceAssignment.incident_id == inc_id)
    for a in db.scalars(mine):
        a.on_scene_at = utcnow() - timedelta(minutes=5)  # long enough on scene to finish
    db.commit()
    simulation_service.advance_synthetic_units(db, simulation_service.get_state(db))  # used to raise KeyError
    db.commit()
    assert {a.status for a in db.scalars(mine)} == {"RESOLVED"}
