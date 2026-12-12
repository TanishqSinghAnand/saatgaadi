"""Multi-turn voice booking: answers to follow-up questions add to the booking instead of starting over."""
import os
import tempfile

import pytest

os.environ.setdefault("SAATHGAADI_DB", os.path.join(tempfile.mkdtemp(), "test.db"))
os.environ.setdefault("SAATHGAADI_SOLVE_SECONDS", "1")
os.environ.setdefault("SAATHGAADI_ASR_WARMUP", "0")

from fastapi.testclient import TestClient  # noqa: E402

from saathgaadi import api  # noqa: E402
from saathgaadi.api import app  # noqa: E402


@pytest.fixture()
def c():
    with TestClient(app) as client:
        client.post("/api/reset")
        client.post("/api/district/khanna")
        yield client


def say(c, text, caller="app-t"):
    return c.post("/api/voice/parse", json={"text": text, "caller": caller, "shipper": "Simran Kaur"}).json()


def test_goods_and_quantity_persist_across_turns(c):
    """The reported loop: ASR heard "Gubi", then "cauliflower", then "4 quintal", and the app kept asking for the goods."""
    r = say(c, "Gubi")
    assert r["slots"]["goods"]["value"] == "Cauliflower" and "goods" in r["unsure"]  # a guess, read back for the farmer to check
    r = say(c, "cauliflower")
    assert r["slots"]["goods"] == {"value": "Cauliflower", "conf": 0.95}
    r = say(c, "4 quintal")
    assert r["slots"]["goods"]["value"] == "Cauliflower" and r["slots"]["kg"]["value"] == 400
    assert r["missing"] == ["from"] and r["say"] == "Which village is the pickup?"
    r = say(c, "Samrala")
    assert r["complete"] and r["slots"]["window"]["value"] == "Tomorrow 5-7 AM"  # perishable goods go early
    assert "Gubi · cauliflower · 4 quintal · Samrala" == r["text"]
    b = c.post("/api/voice/reply", json={"text": "haan", "caller": "app-t"}).json()
    mine = next(s for s in b["trip"]["shares"] if s["id"] == b["booking_id"]) if b["trip"] else None
    booked = c.get("/api/bookings").json()
    me = next(x for x in booked if x["id"] == b["booking_id"])
    assert (me["goods"], me["kg"], me["from"]) == ("Cauliflower", 400, "Samrala")
    assert mine is None or mine["kg"] == 400


def test_third_ask_for_the_same_detail_offers_a_correction_instead(c):
    say(c, "cauliflower 4 quintal")
    second = say(c, "umm")
    assert second["missing"] == ["from"] and second["stuck"] is None  # two asks: still just asking
    first = say(c, "umm")
    assert first["missing"] == ["from"] and first["stuck"] == "from"  # third ask: show the transcript and a picker
    r = c.post("/api/voice/correct", json={"caller": "app-t", "village": "Samrala"}).json()
    assert r["complete"] and r["slots"]["from"]["value"] == "Samrala" and r["stuck"] is None
    assert r["slots"]["goods"]["value"] == "Cauliflower" and r["slots"]["kg"]["value"] == 400
    assert c.post("/api/voice/reply", json={"text": "haan", "caller": "app-t"}).json()["intent"] == "yes"


def test_correction_is_validated(c):
    say(c, "cauliflower")
    assert c.post("/api/voice/correct", json={"caller": "app-t", "goods": "Gold"}).status_code == 422
    assert c.post("/api/voice/correct", json={"caller": "app-t", "village": "Khanna Grain Market"}).status_code == 422
    assert c.post("/api/voice/correct", json={"caller": "app-t", "window": "Midnight"}).status_code == 422
    assert c.post("/api/voice/correct", json={"caller": "nobody", "kg": 100}).status_code == 404


def test_yes_word_inside_an_answer_does_not_book_half_a_booking(c):
    say(c, "cauliflower")
    before = len(c.get("/api/bookings").json())
    r = c.post("/api/voice/reply", json={"text": "ok 4 quintal", "caller": "app-t"}).json()
    assert r["slots"]["kg"]["value"] == 400 and not r["complete"]
    assert len(c.get("/api/bookings").json()) == before


def test_old_draft_is_forgotten(c, monkeypatch):
    say(c, "cauliflower")
    monkeypatch.setattr(api, "DRAFT_SECONDS", 0)
    assert say(c, "4 quintal")["missing"][0] == "goods"


def test_callers_do_not_share_drafts(c):
    say(c, "cauliflower", caller="a")
    assert say(c, "4 quintal", caller="b")["missing"][0] == "goods"
