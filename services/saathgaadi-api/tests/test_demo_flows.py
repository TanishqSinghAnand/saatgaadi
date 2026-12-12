"""The presenter's demo flows: recurring orders, the farmer view, keeping accepted trips, split shipments, local reset."""
import os
import tempfile
from datetime import date

import pytest

os.environ.setdefault("SAATHGAADI_DB", os.path.join(tempfile.mkdtemp(), "test.db"))
os.environ.setdefault("SAATHGAADI_SOLVE_SECONDS", "1")
os.environ.setdefault("SAATHGAADI_ASR_WARMUP", "0")

from fastapi.testclient import TestClient  # noqa: E402

from saathgaadi import api, recurring  # noqa: E402
from saathgaadi.api import app  # noqa: E402

W1, W2 = "Tomorrow 5-7 AM", "Tomorrow 9-11 AM"
MONDAY = date(2026, 12, 7)
SIMRAN = "Simran Kaur"


@pytest.fixture()
def c(monkeypatch):
    monkeypatch.setattr(api, "_today", lambda: MONDAY)
    with TestClient(app) as client:
        client.post("/api/reset")
        client.post("/api/district/khanna")
        yield client


def _order(c, **kw):
    body = {"farmer": SIMRAN, "goods": "Potato", "kg": 300, "village": "Samrala", "window": W1, "days": [1, 3]}
    return c.post("/api/recurring", json={**body, **kw})


def _order_bookings(c, oid):
    return [b for b in c.get("/api/farmer", params={"name": SIMRAN}).json()["bookings"] if b["recurring"] == oid]


def test_next_dates_and_wanted_booking():
    assert [d.isoformat() for d in recurring.next_dates([1, 3], MONDAY)] == ["2026-12-08", "2026-12-10"]
    o = {"id": "RO1", "status": "active", "days": [1]}
    assert recurring.wanted_booking(o, MONDAY) == "RO1-2026-12-08"
    assert recurring.wanted_booking({**o, "status": "paused"}, MONDAY) is None
    assert recurring.wanted_booking({**o, "days": [2]}, MONDAY) is None  # does not run tomorrow


def test_recurring_order_books_only_tomorrow_and_never_duplicates(c):
    r = _order(c)
    assert r.status_code == 201, r.text
    o = r.json()
    assert [(u["date"], u["state"]) for u in o["upcoming"]] == [("2026-12-08", "booked"), ("2026-12-10", "scheduled")]
    assert [b["id"] for b in _order_bookings(c, o["id"])] == [f"{o['id']}-2026-12-08"]

    body = {"farmer": SIMRAN, "goods": "Potato", "kg": 350, "village": "Samrala", "window": W1, "days": [1, 3]}
    assert c.put(f"/api/recurring/{o['id']}", json=body).status_code == 200
    mine = _order_bookings(c, o["id"])
    assert len(mine) == 1 and mine[0]["kg"] == 350  # edited in place, not added again

    assert c.post(f"/api/recurring/{o['id']}/pause").json()["upcoming"][0]["state"] == "paused"
    assert _order_bookings(c, o["id"]) == []
    c.post(f"/api/recurring/{o['id']}/resume")
    c.post(f"/api/recurring/{o['id']}/resume")
    assert [b["id"] for b in _order_bookings(c, o["id"])] == [f"{o['id']}-2026-12-08"]

    c.post(f"/api/recurring/{o['id']}/cancel")
    farmer = c.get("/api/farmer", params={"name": SIMRAN}).json()
    assert farmer["recurring"] == [] and farmer["bookings"] == []
    assert c.post(f"/api/recurring/{o['id']}/resume").status_code == 404


def test_order_that_does_not_run_tomorrow_books_nothing_yet(c):
    o = _order(c, days=[4]).json()  # Friday only; tomorrow is Tuesday
    assert [u["state"] for u in o["upcoming"]] == ["scheduled"]
    assert _order_bookings(c, o["id"]) == []


def test_recurring_order_validation(c):
    assert _order(c, village="Nowhere").status_code == 422
    assert _order(c, days=[7]).status_code == 422
    assert _order(c, days=[]).status_code == 422


def _trip_with(c, vid, window):
    return next(t for t in c.get("/api/trips").json() if t["vehicle"]["id"] == vid and t["window"] == window)


def test_accepted_trip_survives_unrelated_replan_and_is_reoffered_when_it_changes(c):
    t = _trip_with(c, "V1", W1)
    assert c.post(f"/api/trips/{t['id']}/accept", json={"vehicle_id": "V1"}).json()["status"] == "accepted"

    c.post("/api/bookings", json={"shipper": "Other", "goods": "Potato", "kg": 300, "village": "Bija", "window": W2})
    same = next(x for x in c.get("/api/trips").json() if {s["id"] for s in x["shares"]} == {s["id"] for s in t["shares"]})
    assert same["status"] == "accepted"  # a booking in another window does not undo the acceptance

    r = c.post("/api/bookings", json={"shipper": SIMRAN, "goods": "Potato", "kg": 300, "village": "Samrala", "window": W1}).json()
    joined = r["trip"]
    assert joined and joined["vehicle"]["id"] == "V1" and joined["status"] == "offered"  # changed trip: driver must accept again


def test_farmer_view_shows_price_and_honest_no_vehicle_state(c):
    c.post("/api/bookings", json={"shipper": SIMRAN, "goods": "Potato", "kg": 300, "village": "Samrala", "window": W1})
    big = c.post("/api/bookings", json={"shipper": SIMRAN, "goods": "Paddy", "kg": 4000, "village": "Doraha", "window": W1}).json()
    assert big["trip"] is None and "solo" not in big["note"].lower() and "no vehicle has been booked" in big["note"]
    views = {b["kg"]: b for b in c.get("/api/farmer", params={"name": SIMRAN}).json()["bookings"]}
    small = views[300]
    assert small["state"] == "offered" and small["trip"]["pays"] < small["trip"]["solo"] and small["trip"]["pickup_minute"] is not None
    assert views[4000]["state"] == "unplanned" and views[4000]["too_big"] and views[4000]["max_cap"] == 3000


def test_split_preview_changes_nothing_and_confirm_replaces_the_booking(c):
    bid = c.post("/api/bookings", json={"shipper": SIMRAN, "goods": "Paddy", "kg": 4000, "village": "Doraha", "window": W2}).json()["booking_id"]
    before = c.get("/api/trips").json()
    p = c.post(f"/api/bookings/{bid}/split/preview").json()
    assert [x["kg"] for x in p["parts"]] == [2000, 2000]
    assert c.get("/api/trips").json() == before  # preview only
    assert any(b["id"] == bid for b in c.get("/api/bookings").json())

    assert c.post(f"/api/bookings/{bid}/split/confirm", json={"parts": [3500, 500]}).status_code == 422  # 3500 fits no vehicle
    r = c.post(f"/api/bookings/{bid}/split/confirm", json={"parts": [2000, 2000]})
    assert r.status_code == 200, r.text
    ids = {b["id"] for b in c.get("/api/bookings").json()}
    assert bid not in ids and {f"{bid}-1", f"{bid}-2"} <= ids
    if p["feasible"]:
        assert all(b["trip"] for b in r.json()["bookings"])


def test_recurring_bookings_cannot_be_split(c):
    o = _order(c, kg=4000).json()
    assert c.post(f"/api/bookings/{o['id']}-2026-12-08/split/preview").status_code == 409


def test_demo_reset_only_from_this_machine(monkeypatch):
    with TestClient(app) as remote:
        assert remote.post("/api/demo/reset").status_code == 403  # not a loopback client
    with TestClient(app, base_url="http://127.0.0.1:8010", client=("127.0.0.1", 50000)) as local:
        assert local.post("/api/demo/reset").json()["ok"] is True
        assert local.post("/api/demo/reset", headers={"X-Forwarded-For": "8.8.8.8"}).status_code == 403  # tunnel / proxy
        assert local.post("/api/demo/reset", headers={"Host": "abc.ngrok-free.app"}).status_code == 403
        monkeypatch.setattr(api, "PUBLIC", True)
        assert local.post("/api/demo/reset").status_code == 403
