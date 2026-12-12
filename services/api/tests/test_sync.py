"""Store-and-forward sync: idempotency, integrity, relay paths, late packets, conflicts."""

from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import auth, make_packet, relay


def push(client: TestClient, headers: dict[str, str], packets: list[dict], device: str = "dev-test") -> list[dict]:
    r = client.post("/api/v1/sync/push", headers=headers, json={"deviceId": device, "packets": packets})
    assert r.status_code == 200, r.text
    return r.json()["results"]


def test_sos_is_accepted_and_duplicates_are_reacknowledged(
    client: TestClient, tokens: dict[str, str], reset: None
) -> None:
    h = auth(tokens, "citizen")
    p = make_packet(
        "SOS",
        "phone-A",
        {
            "emergencyType": "TRAPPED",
            "people": 4,
            "injured": 1,
            "critical": True,
            "description": "water inside, 4 trapped",
        },
    )
    first = push(client, h, [p])[0]
    assert first["status"] == "ACCEPTED"
    assert first["incidentId"].startswith("INC-")
    again = push(client, h, [p])[0]
    assert again["status"] == "DUPLICATE"
    assert again["incidentId"] == first["incidentId"]  # same ack, relay can stop retrying
    inc = client.get(f"/api/v1/incidents/{first['incidentId']}", headers=auth(tokens, "command")).json()["incident"]
    assert inc["isSos"] is True and inc["priority"] == "P1" and inc["reportCount"] == 1


def test_integrity_and_schema_failures_are_rejected_individually(client: TestClient, tokens: dict[str, str]) -> None:
    h = auth(tokens, "citizen")
    good = make_packet("INCIDENT_REPORT", "phone-B", {"type": "POWER_OUTAGE", "description": "no power"}, priority="P3")
    tampered = dict(make_packet("SOS", "phone-B", {"people": 2}))
    tampered["payload"] = {"people": 20}
    bad_lat = make_packet("SOS", "phone-B", {"people": 1}, lat=123.0)
    results = {r["packetId"]: r for r in push(client, h, [good, tampered, bad_lat, {"id": "garbage"}])}
    assert results[good["id"]]["status"] == "ACCEPTED"
    assert results[tampered["id"]]["status"] == "REJECTED" and results[tampered["id"]]["reason"] == "INVALID_CHECKSUM"
    assert results[bad_lat["id"]]["reason"] == "INVALID_SCHEMA"
    assert results["garbage"]["status"] == "REJECTED"


def test_relayed_packet_records_path_and_hops(client: TestClient, tokens: dict[str, str], reset: None) -> None:
    p = relay(
        make_packet("SOS", "phone-origin", {"emergencyType": "FLOOD", "people": 3}), "phone-B", "phone-C", "gateway-G"
    )
    res = push(client, auth(tokens, "citizen2"), [p], device="gateway-G")[0]
    assert res["status"] == "ACCEPTED"
    msgs = client.get("/api/v1/relay/messages", headers=auth(tokens, "command")).json()
    m = next(x for x in msgs if x["id"] == p["id"])
    assert m["hopCount"] == 3 and m["ttl"] == 5 and m["via"] == "NEARBY"
    assert [h["deviceId"] for h in m["relayPath"]] == ["phone-origin", "phone-B", "phone-C", "gateway-G"]
    tl = client.get(f"/api/v1/incidents/{res['incidentId']}/timeline", headers=auth(tokens, "command")).json()
    assert [e["type"] for e in tl].count("RELAYED") == 3


def test_late_packets_are_accepted_not_discarded(client: TestClient, tokens: dict[str, str]) -> None:
    p = make_packet(
        "INCIDENT_REPORT",
        "phone-late",
        {"type": "FLOOD", "description": "water rising"},
        created="2026-09-29T08:00:00.000Z",
        expires="2026-09-29T09:00:00.000Z",
        priority="P3",
    )
    res = push(client, auth(tokens, "citizen"), [p])[0]
    assert res["status"] in ("ACCEPTED_LATE", "EXPIRED")


def test_signed_packets_prove_origin_and_forgeries_fail(client: TestClient, tokens: dict[str, str]) -> None:
    h = auth(tokens, "citizen")
    key = client.post("/api/v1/devices/register", headers=h, json={"deviceId": "citizen-phone-1"}).json()["packetKey"]
    ok = make_packet(
        "SAFETY_CHECKIN", "citizen-phone-1", {"status": "SAFE"}, user_id="usr-citizen", device_key=key, priority="P2"
    )
    # relayed by someone else's phone - the signature still proves the origin
    res = push(client, auth(tokens, "citizen2"), [relay(ok, "other-phone")], device="other-phone")[0]
    assert res["status"] == "ACCEPTED"
    forged = make_packet(
        "SAFETY_CHECKIN",
        "citizen-phone-1",
        {"status": "NEEDS_HELP"},
        user_id="usr-citizen",
        device_key="not-the-key",
        priority="P2",
    )
    assert push(client, auth(tokens, "citizen2"), [forged])[0]["reason"] == "INVALID_SIGNATURE"
    unsigned = make_packet("SAFETY_CHECKIN", "unknown-phone", {"status": "SAFE"}, user_id="usr-citizen", priority="P2")
    assert (
        push(client, auth(tokens, "citizen2"), [unsigned], device="other-phone")[0]["reason"]
        == "UNAUTHENTICATED_ORIGIN"
    )


def test_shelter_checkins_are_idempotent_deltas(client: TestClient, tokens: dict[str, str], reset: None) -> None:
    h = auth(tokens, "citizen")
    before = next(s for s in client.get("/api/v1/shelters", headers=h).json() if s["id"] == "SH-01")["currentOccupancy"]
    p = make_packet("SHELTER_CHECKIN", "phone-S", {"shelterId": "SH-01", "people": 4, "direction": "IN"}, priority="P3")
    push(client, h, [p])
    push(client, h, [p])  # retried upload must not double count
    after = next(s for s in client.get("/api/v1/shelters", headers=h).json() if s["id"] == "SH-01")["currentOccupancy"]
    assert after == before + 4


def test_pull_returns_fate_of_my_packets(client: TestClient, tokens: dict[str, str], reset: None) -> None:
    h = auth(tokens, "citizen")
    p = make_packet("SOS", "citizen-pull-phone", {"emergencyType": "MEDICAL", "people": 1}, user_id="usr-citizen")
    res = push(client, h, [p], device="citizen-pull-phone")[0]
    pulled = client.get("/api/v1/sync/pull", headers=h, params={"deviceId": "citizen-pull-phone"}).json()
    mine = {m["packetId"]: m for m in pulled["mySubmissions"]}
    assert mine[p["id"]]["incidentId"] == res["incidentId"]
    assert mine[p["id"]]["acknowledgedAt"] is None
    assert pulled["alerts"] and pulled["shelters"] and pulled["hazards"] and pulled["cursor"]
    # operator acknowledgement becomes visible to the citizen on the next pull
    client.post(
        f"/api/v1/incidents/{res['incidentId']}/confirm-priority",
        headers=auth(tokens, "command"),
        json={"priority": "P1"},
    )
    later = client.get(
        "/api/v1/sync/pull", headers=h, params={"deviceId": "citizen-pull-phone", "cursor": pulled["cursor"]}
    ).json()
    assert {m["packetId"]: m for m in later["mySubmissions"]}[p["id"]]["acknowledgedAt"] is not None
    assert client.post(
        "/api/v1/sync/ack", headers=h, json={"deviceId": "citizen-pull-phone", "cursor": later["cursor"]}
    ).json()["ok"]
    status = client.get("/api/v1/sync/status", headers=h, params={"packetIds": p["id"]}).json()
    assert status["packets"][0]["status"] == "ACCEPTED"
