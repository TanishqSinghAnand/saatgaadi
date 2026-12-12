import base64
import os
import tempfile
import urllib.parse

import httpx
import pytest

os.environ.setdefault("SAATHGAADI_DB", os.path.join(tempfile.mkdtemp(), "sms.db"))
os.environ.setdefault("SAATHGAADI_SOLVE_SECONDS", "1")
os.environ["SAATHGAADI_ASR_WARMUP"] = "0"

from fastapi.testclient import TestClient  # noqa: E402

from saathgaadi import sms  # noqa: E402

FAKE_SID, FAKE_TOKEN = "AC" + "0" * 32, "f" * 32
REAL = sms.config()  # read before any test swaps in fake credentials


@pytest.fixture()
def fake_twilio(monkeypatch):
    monkeypatch.setenv("TWILIO_ACCOUNT_SID", FAKE_SID)
    monkeypatch.setenv("TWILIO_AUTH_TOKEN", FAKE_TOKEN)
    monkeypatch.setenv("TWILIO_FROM_NUMBER", sms.TEST_FROM)


# ---- pure helpers ----
def test_signature_round_trip_and_tamper():
    url, params = "https://example.test/api/sms/twilio", {"From": "+919876543210", "Body": "kall 20 quintal jhona", "To": "+15005550006"}
    sig = sms.signature(url, params, FAKE_TOKEN)
    assert sms.verify(url, params, sig, FAKE_TOKEN)
    assert not sms.verify(url, {**params, "Body": "kall 99 quintal jhona"}, sig, FAKE_TOKEN)
    assert not sms.verify(url + "?x=1", params, sig, FAKE_TOKEN)
    assert not sms.verify(url, params, None, FAKE_TOKEN)


def test_segments_gsm_vs_unicode():
    assert sms.segments("a" * 160) == {"encoding": "GSM-7", "chars": 160, "segments": 1}
    assert sms.segments("a" * 161)["segments"] == 2
    assert sms.segments("ਕੱਲ੍ਹ ਸਵੇਰੇ")["encoding"] == "UCS-2"
    for kind, by_lang in sms.TEMPLATES.items():  # every template stays in the cheap encoding
        for lang in by_lang:
            text = sms.render(kind, lang, kg=500, goods="Tomato", village="Samrala", when="tomorrow 5-7 AM", pays="Rs 529",
                              solo="Rs 2,564", trip="T3", reg="PB-10 T 4412", owner="Gurdev Singh", time="5:40 AM",
                              stops="Samrala > Doraha", mandi="Khanna Grain Market", out_kg=1950, back_kg=800, fare="Rs 3,943")
            seg = sms.segments(text)
            assert seg["encoding"] == "GSM-7", (kind, lang)
            assert seg["segments"] <= 2, (kind, lang, len(text))


def test_mask_and_twiml_escaping():
    assert sms.mask("+919876543210") == "+xxxxxxxx3210"
    assert sms.twiml("Rs 5 & <ok>") == '<?xml version="1.0" encoding="UTF-8"?><Response><Message>Rs 5 &amp; &lt;ok&gt;</Message></Response>'


def test_user_sid_is_reported_clearly(monkeypatch):
    monkeypatch.setenv("TWILIO_ACCOUNT_SID", "US" + "1" * 32)
    monkeypatch.setenv("TWILIO_AUTH_TOKEN", FAKE_TOKEN)
    st = sms.status()
    assert not st["configured"] and "User SID" in st["problem"]


# ---- sending, against a mock Twilio ----
def test_send_posts_the_right_request(fake_twilio):
    seen = {}

    def handler(req: httpx.Request) -> httpx.Response:
        seen["url"], seen["auth"] = str(req.url), req.headers["authorization"]
        seen["form"] = dict(urllib.parse.parse_qsl(req.content.decode()))
        return httpx.Response(201, json={"sid": "SM123", "status": "queued"})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        r = sms.send("+919876543210", "hello", client=client)
    assert r["sid"] == "SM123" and r["status"] == "queued" and r["to"] == "+xxxxxxxx3210"
    assert seen["url"] == f"{sms.API}/Accounts/{FAKE_SID}/Messages.json"
    assert seen["auth"] == "Basic " + base64.b64encode(f"{FAKE_SID}:{FAKE_TOKEN}".encode()).decode()
    assert seen["form"] == {"To": "+919876543210", "From": sms.TEST_FROM, "Body": "hello"}


def test_send_maps_twilio_errors(fake_twilio):
    def handler(req):
        return httpx.Response(400, json={"code": 21211, "message": "The 'To' number is not a valid phone number."})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client, pytest.raises(sms.SmsError) as e:
        sms.send("+15005550001", "x", client=client)
    assert e.value.code == 21211 and e.value.status == 400


# ---- inbound webhook + notifications through the API ----
@pytest.fixture()
def api(fake_twilio, monkeypatch):
    from saathgaadi.api import app

    sent = []
    monkeypatch.setattr(sms, "send", lambda to, body, client=None: sent.append((to, body)) or
                        {"sid": "SMtest", "status": "queued", "to": sms.mask(to), **sms.segments(body)})
    with TestClient(app) as c:
        c.post("/api/reset")
        yield c, sent


def post_sms(c, sender, body, sign=True):
    url = "http://testserver/api/sms/twilio"
    params = {"From": sender, "To": sms.TEST_FROM, "Body": body, "MessageSid": "SMx"}
    headers = {"X-Twilio-Signature": sms.signature(url, params, FAKE_TOKEN)} if sign else {}
    return c.post("/api/sms/twilio", data=params, headers=headers)


def test_webhook_rejects_unsigned_requests(api):
    c, _ = api
    assert post_sms(c, "+919876543210", "tomorrow 10 bag wheat from Doraha", sign=False).status_code == 403


def test_sms_booking_end_to_end_in_punjabi(api):
    c, _ = api
    c.post("/api/district/jalandhar")
    r = post_sms(c, "+919876543210", "Kall savere 15 quintal aloo Kartarpur ton mandi")
    assert r.status_code == 200 and r.headers["content-type"].startswith("application/xml")
    assert "Theek aa" in r.text and "Kartarpur" in r.text
    r2 = post_sms(c, "+919876543210", "haanji")
    assert "Tuhada hissa Rs" in r2.text and "book" in r2.text
    booking = [b for b in c.get("/api/bookings").json() if b["shipper"].startswith("SMS")]
    assert booking and booking[0]["from"] == "Kartarpur"
    c.post("/api/district/khanna")


def test_punjabi_no_reply_does_not_crash(api):
    c, _ = api
    c.post("/api/district/jalandhar")
    post_sms(c, "+919876543211", "Kall savere 15 quintal aloo Kartarpur ton mandi")
    assert "pher bolo" in post_sms(c, "+919876543211", "nahi").text
    c.post("/api/district/khanna")


def test_transporter_gets_offer_by_sms_and_accepts_by_reply(api):
    c, sent = api
    phone = "+919811112222"
    v = c.post("/api/transporters", json={"owner": "Test Driver", "type": "Mini truck", "reg": "PB-10 Z 1234", "cap": 3000,
                                         "base": "Samrala", "phone": phone, "lang": "hi"}).json()
    # a shipper with a phone on the same trip, so we can see the confirmation go out
    post_sms(c, "+919800000001", "tomorrow morning 10 bag wheat from Samrala to Khanna mandi")
    post_sms(c, "+919800000001", "yes")
    trips = c.get("/api/trips").json()
    t = next(t for t in trips if v["id"] in t["queue"] and any(s["shipper"].startswith("SMS") for s in t["shares"]))
    for vid in t["queue"][: t["queue"].index(v["id"])]:  # earlier vehicles pass, so the offer reaches our driver
        c.post(f"/api/trips/{t['id']}/skip", json={"vehicle_id": vid})
    assert any(to == phone and f"YES {t['id']}" in body for to, body in sent), sent
    r = post_sms(c, phone, f"YES {t['id']}")
    assert "accepted" in r.text
    assert c.get(f"/api/trips/{t['id']}").json()["status"] == "accepted"
    # the shipper booked in English, so the confirmation is in English, with the new vehicle and pickup time
    assert any(to == "+919800000001" and "confirmed" in body and "PB-10 Z 1234" in body for to, body in sent), sent


def test_logs_never_show_full_numbers(api):
    c, _ = api
    post_sms(c, "+919876543210", "tomorrow 10 bag wheat from Doraha")
    logs = c.get("/api/sms/log").json()
    assert logs and all("9876543210" not in (e["text"] + e["sub"]) for e in logs)


# ---- the real Twilio API with your TEST credentials (skipped until .env holds valid ones) ----
live = pytest.mark.skipif(not (REAL["ok"] and REAL["from"] == sms.TEST_FROM), reason="Twilio test credentials not configured")


@live
def test_live_twilio_test_credentials(monkeypatch):
    for k, v in (("TWILIO_ACCOUNT_SID", REAL["sid"]), ("TWILIO_AUTH_TOKEN", REAL["token"]), ("TWILIO_FROM_NUMBER", REAL["from"])):
        monkeypatch.setenv(k, v)
    ok = sms.send("+919000000000", sms.render("booked", "pa", kg=500, goods="Paddy", village="Samrala", when="tomorrow 5-7 AM",
                                              pays="Rs 529", solo="Rs 2,564"))
    assert ok["sid"].startswith("SM") and ok["status"] in ("queued", "sent", "accepted")
    with pytest.raises(sms.SmsError) as e:  # Twilio's magic "invalid number"
        sms.send("+15005550001", "x")
    assert e.value.code == 21211
