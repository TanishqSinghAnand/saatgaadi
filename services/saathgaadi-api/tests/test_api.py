import os
import tempfile

import pytest

os.environ["SAATHGAADI_DB"] = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["SAATHGAADI_SOLVE_SECONDS"] = "1"
os.environ["SAATHGAADI_ASR_WARMUP"] = "0"

from fastapi.testclient import TestClient  # noqa: E402

from saathgaadi.api import app  # noqa: E402

W1 = "Tomorrow 5-7 AM"


@pytest.fixture()
def c():
    with TestClient(app) as client:
        client.post("/api/reset")
        yield client


def test_plan_serves_every_demo_load_on_time(c):
    m = c.get("/api/metrics").json()
    assert m["solver"] == "ortools" and m["unserved"] == []
    assert m["pooled"]["late_trips"] == 0 and m["pooled"]["vehicle_clashes"] == 0
    assert m["pooled"]["cost_per_kg"] < m["baseline"]["cost_per_kg"]


def test_book_from_app_lands_on_a_trip_with_a_fair_price(c):
    r = c.post("/api/bookings", json={"shipper": "Test Farmer", "goods": "Tomato", "kg": 300, "village": "Samrala", "window": W1})
    assert r.status_code == 201
    t = r.json()["trip"]
    me = next(s for s in t["shares"] if s["id"] == r.json()["booking_id"])
    assert 0 < me["pays"] < me["solo"]
    # the rest, if any, is a platform subsidy; each share is rounded to 3 decimals in the API
    assert sum(s["share"] for s in t["shares"]) <= 1 + 0.0005 * len(t["shares"])


def test_voice_booking_needs_a_yes(c):
    p = c.post("/api/voice/parse", json={"text": "Kal subah 20 crate tamatar Samrala se mandi", "caller": "call-1"}).json()
    assert p["complete"] and "Sahi hai" in p["say"]
    assert c.post("/api/voice/reply", json={"text": "hmm", "caller": "call-1"}).json()["intent"] is None
    r = c.post("/api/voice/reply", json={"text": "haan", "caller": "call-1"}).json()
    assert r["intent"] == "yes" and r["trip"] is not None and "Your share" in r["say"]


def test_incomplete_voice_booking_asks_for_the_missing_slot(c):
    p = c.post("/api/voice/parse", json={"text": "kal 5 quintal pyaz bhejna hai", "caller": "call-2"}).json()
    assert p["missing"] == ["from"] and p["say"] == "Kis gaon se uthana hai?"


def test_sms_booking_then_yes(c):
    first = c.post("/api/sms/inbound", json={"sender": "+910000000001", "body": "tomorrow morning 10 bag wheat from Doraha"}).json()
    assert first["complete"]
    done = c.post("/api/sms/inbound", json={"sender": "+910000000001", "body": "yes"}).json()
    assert done["intent"] == "yes"


def test_skip_reoffers_to_next_vehicle_and_cancel_after_accept(c):
    t = c.get("/api/trips").json()[0]
    first, second = t["queue"][0], t["queue"][1]
    assert c.post(f"/api/trips/{t['id']}/accept", json={"vehicle_id": second}).status_code == 409
    after_skip = c.post(f"/api/trips/{t['id']}/skip", json={"vehicle_id": first}).json()
    assert after_skip["vehicle"]["id"] == second and after_skip["status"] == "offered"
    assert c.post(f"/api/trips/{t['id']}/accept", json={"vehicle_id": second}).json()["status"] == "accepted"
    after_cancel = c.post(f"/api/trips/{t['id']}/cancel", json={"vehicle_id": second}).json()
    assert after_cancel["status"] in ("offered", "needs_vehicle") and after_cancel["vehicle"]["id"] != second
    texts = [e["text"] for e in c.get("/api/events").json()]
    assert any("skipped" in x for x in texts) and any("cancelled" in x for x in texts)


def test_onboard_transporter_joins_the_fleet(c):
    r = c.post("/api/transporters", json={"owner": "New Owner", "type": "Pickup", "reg": "PB-10 Z 9999", "cap": 1000, "base": "Payal"})
    assert r.status_code == 201
    ids = [v["id"] for v in c.get("/api/district").json()["vehicles"]]
    assert r.json()["id"] in ids


def test_heuristic_can_be_selected(c):
    assert c.post("/api/pool?solver=heuristic").json()["solver"] == "heuristic"
    assert c.post("/api/pool?solver=nope").status_code == 422


def test_bad_village_rejected(c):
    r = c.post("/api/bookings", json={"shipper": "X", "goods": "Tomato", "kg": 100, "village": "Atlantis", "window": W1})
    assert r.status_code == 422


def test_switch_to_jalandhar_and_book_in_punjabi(c):
    d = c.post("/api/district/jalandhar").json()
    assert d["mandi"] == "Jalandhar Mandi" and d["available"] == ["jalandhar", "khanna"]
    p = c.post("/api/voice/parse", json={"text": "Kall savere 15 quintal aloo Kartarpur ton mandi", "caller": "pb-1"}).json()
    assert p["lang"] == "pa" and p["complete"]
    r = c.post("/api/voice/reply", json={"text": "haanji", "caller": "pb-1"}).json()
    assert r["intent"] == "yes"
    m = c.get("/api/metrics").json()
    assert m["pooled"]["late_trips"] == 0 and m["pooled"]["cost_per_kg"] < m["baseline"]["cost_per_kg"]
    assert c.post("/api/district/atlantis").status_code == 404
    c.post("/api/district/khanna")


# ---- voice notes (runs the real speech model; skipped where it is not installed) ----
from pathlib import Path  # noqa: E402

from saathgaadi import asr  # noqa: E402

FIX = Path(__file__).parent / "fixtures"
needs_model = pytest.mark.skipif(not asr.available()["turbo"], reason="speech model not installed")


@needs_model
def test_voice_note_becomes_a_booking_and_language_is_remembered(c):
    wav = (FIX / "en_potato_samrala.wav").read_bytes()
    r = c.post("/api/voice/audio", data={"caller": "wa-1", "lang": "en"}, files={"audio": ("note.wav", wav, "audio/wav")})
    assert r.status_code == 200, r.text
    j = r.json()
    s = j["slots"]
    assert (s["goods"]["value"], s["kg"]["value"], s["from"]["value"]) == ("Potato", 1500, "Samrala")
    assert j["asr"]["lang"] == "en" and j["complete"]
    # second note from the same caller: no language sent, the remembered one is used (no detection pass)
    r2 = c.post("/api/voice/audio", data={"caller": "wa-1"}, files={"audio": ("note.wav", wav, "audio/wav")}).json()
    assert r2["asr"]["lang"] == "en" and r2["asr"]["lang_conf"] == 1.0
    assert c.post("/api/voice/reply", json={"text": "yes", "caller": "wa-1"}).json()["intent"] == "yes"


@needs_model
def test_broken_audio_is_rejected(c):
    r = c.post("/api/voice/audio", data={"caller": "wa-2"}, files={"audio": ("note.ogg", b"not audio at all", "audio/ogg")})
    assert r.status_code == 422


@pytest.mark.parametrize("solver", ["annealing", "qubo"])
def test_pool_with_annealing_solvers(c, solver):
    m = c.post(f"/api/pool?solver={solver}&seconds=1").json()
    assert m["solver"] == solver and m["pooled"]["late_trips"] == 0


def test_qubo_export(c):
    q = c.get("/api/qubo").json()
    assert q["variables"] == q["assignment_variables"] + q["slack_variables"] and q["quadratic_terms"] > 0
    full = c.get("/api/qubo?full=true").json()
    assert len(full["quadratic"]) == q["quadratic_terms"] and any(k.startswith("x[") for k in full["linear"])


def test_public_mode_blocks_reset_and_limits_posts(c, monkeypatch):
    from saathgaadi import api
    monkeypatch.setattr(api, "PUBLIC", True)
    api._hits.clear()
    assert c.post("/api/reset").status_code == 403
    assert c.post("/api/sms/send", json={}).status_code == 403
    codes = {c.post("/api/voice/parse", json={"text": "x"}).status_code for _ in range(95)}
    assert 429 in codes
    api._hits.clear()
