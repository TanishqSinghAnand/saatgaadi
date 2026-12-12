"""SaathGaadi API: bookings (app, voice, SMS, IVR), pooling, prices, transporter offers and metrics.

Run:  uvicorn saathgaadi.api:app --port 8010
The mobile app in apps/saathgaadi-web is served at / when it is found next to this service.
"""
from __future__ import annotations

import os
import re
import threading
import time
from datetime import date, timedelta
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, Request, Response, UploadFile
from starlette.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import asr, nlu, recurring, sms
from .domain import BACKHAUL_RATE, FEE, FIXED, PER_KM, PREMIUM, District, Load, Trip, Vehicle
from .evaluate import MAX_OF_SOLO, schedule, summarize
from .solvers import annealing, heuristic, ortools_solver, qubo
from .solvers.common import make_router
from .store import Store

ROOT = Path(__file__).resolve().parents[1]
DB = Path(os.environ.get("SAATHGAADI_DB", ROOT / "data" / "saathgaadi.db"))
WEB = Path(os.environ.get("SAATHGAADI_WEB") or (ROOT.parents[1] / "apps" / "saathgaadi-web" if len(ROOT.parents) > 1 else ROOT / "web"))
SOLVE_SECONDS = float(os.environ.get("SAATHGAADI_SOLVE_SECONDS", "2"))
DISTRICT = os.environ.get("SAATHGAADI_DISTRICT", "khanna")
ASR_WARMUP = os.environ.get("SAATHGAADI_ASR_WARMUP", "1") == "1"
MAX_AUDIO_BYTES = 10 * 1024 * 1024
# the public https address Twilio calls (e.g. a tunnel); needed to check webhook signatures behind a proxy
PUBLIC_URL = os.environ.get("SAATHGAADI_PUBLIC_URL", "").rstrip("/")
VALIDATE_TWILIO = os.environ.get("SAATHGAADI_TWILIO_VALIDATE", "1") == "1"
PHONE_RE = r"^\+[1-9][0-9]{7,14}$"


SOLVERS = {
    "ortools": lambda d, s: ortools_solver.solve(d, s),
    "annealing": lambda d, s: annealing.solve(d, s),
    "qubo": lambda d, s: qubo.solve(d, s),
    "heuristic": lambda d, s: heuristic.solve(d, deadhead=True),
}


class Planner:
    """Holds the district, today's loads and the current pooled plan."""

    def __init__(self, store: Store):
        self.store = store
        self.lock = threading.Lock()
        self.solver = "ortools"
        self.key = DISTRICT
        self.plan: dict = {}
        self.offer_idx: dict[str, int] = {}
        self.status: dict[str, str] = {}

    def district(self) -> District:
        d = District.demo(self.key)
        d.requests += [Load.from_dict(b) for b in self.store.bookings() if b.get("district") == self.key]
        d.vehicles += [Vehicle.from_dict(v) for v in self.store.vehicles() if v.get("district") == self.key]
        return d

    def replan(self, solver: str | None = None, seconds: float | None = None, keep_status: bool = True) -> dict:
        with self.lock:
            # a trip with the same window and the same loads keeps who it is offered to and its status (accepted,
            # passed on...); a trip whose loads changed is a new offer the driver must accept again
            old = {(t.window, frozenset(r.id for r in t.reqs)): (self.offered_to(t), self.status.get(t.id))
                   for t in self.plan.get("trips", [])} if keep_status else {}
            self.solver = solver or self.solver
            d = self.district()
            t0 = time.perf_counter()
            res = SOLVERS[self.solver](d, seconds or SOLVE_SECONDS)
            self.plan = {"district": d, "trips": res["trips"], "unassigned_back": res["unassigned_back"],
                         "summary": summarize(d, res["trips"], res["unassigned_back"]),
                         "solver": self.solver, "ms": (time.perf_counter() - t0) * 1000}
            self.offer_idx, self.status = {}, {}
            for t in res["trips"]:
                v, st = old.get((t.window, frozenset(r.id for r in t.reqs)), (None, None))
                idx = next((i for i, q in enumerate(t.queue) if v is not None and q.id == v.id), None)
                if st == "needs_vehicle":
                    idx = len(t.queue)
                elif idx is None or st is None:
                    idx, st = 0, "offered"
                self.offer_idx[t.id], self.status[t.id] = idx, st
            return self.plan

    def trip(self, tid: str) -> Trip:
        for t in self.plan["trips"]:
            if t.id == tid:
                return t
        raise HTTPException(404, f"No trip {tid}")

    def offered_to(self, t: Trip) -> Vehicle | None:
        i = self.offer_idx.get(t.id, 0)
        return t.queue[i] if i < len(t.queue) else None


store = Store(DB)
planner = Planner(store)
app = FastAPI(title="SaathGaadi API", version="0.2.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

PUBLIC = os.environ.get("SAATHGAADI_PUBLIC") == "1"  # set when the API is reachable from the internet
_hits: dict[str, list[float]] = {}


@app.middleware("http")
async def public_guard(request, call_next):
    """In public mode: no resets or test-SMS sends, and 90 POSTs per minute per client."""
    if PUBLIC and request.method == "POST":
        if request.url.path in ("/api/reset", "/api/sms/send"):
            return JSONResponse({"detail": "disabled on the public demo"}, status_code=403)
        ip = (request.headers.get("cf-connecting-ip") or request.headers.get("x-forwarded-for") or (request.client.host if request.client else "?")).split(",")[0]
        now = time.time()
        h = _hits[ip] = [t for t in _hits.get(ip, []) if now - t < 60] + [now]
        if len(h) > 90:
            return JSONResponse({"detail": "too many requests, try again in a minute"}, status_code=429)
    return await call_next(request)


@app.on_event("startup")
def _startup() -> None:
    planner.replan()
    if ASR_WARMUP and any(asr.available().values()):
        threading.Thread(target=asr.warm_up, daemon=True).start()


# ---------- serialisers ----------
def trip_json(t: Trip, d: District) -> dict:
    sc = schedule(d, t)
    v = planner.offered_to(t)
    return {
        "id": t.id, "window": t.window, "status": planner.status.get(t.id, "offered"),
        "vehicle": (v or t.vehicle).to_dict(), "stops": t.stops, "drops": t.drops,
        "pickup_times": [{"village": x, "minute": round(m)} for x, m in sc["times"]],
        "arrive_mandi_minute": round(sc["arrive_mandi"]), "late_min": round(sc["late_min"], 1),
        "out_km": round(t.out_km, 1), "ret_km": round(t.ret_km, 1), "out_load": t.out_load, "back_load": t.back_load,
        "fill": round(t.fill, 3), "fare": round(t.fare), "earn_out": round(t.earn_out), "earn_back": round(t.earn_back),
        "subsidy": round(t.subsidy),
        "shares": [{k: (round(v, 3) if isinstance(v, float) else v) for k, v in s.items() if not k.startswith("_")} for s in t.shares],
        "back_shares": [{k: (round(v, 3) if isinstance(v, float) else v) for k, v in s.items() if not k.startswith("_")} for s in t.back_shares],
        "queue": [q.id for q in t.queue],
    }


def summary_json() -> dict:
    s = planner.plan["summary"]
    r = lambda x: {k: (round(v, 3) if isinstance(v, float) else v) for k, v in x.items()}  # noqa: E731
    return {"solver": planner.plan["solver"], "ms": round(planner.plan["ms"]), "baseline": r(s["baseline"]),
            "pooled": r(s["pooled"]), "unserved": s["unserved"], "unassigned_back": s["unassigned_back"],
            "vehicles_used": s["vehicles_used"]}


# ---------- models ----------
class BookingIn(BaseModel):
    shipper: str = Field(min_length=1, max_length=80)
    goods: str = Field(min_length=1, max_length=60)
    kg: int = Field(gt=0, le=5000)
    village: str
    window: str
    perishable: bool | None = None


class VoiceIn(BaseModel):
    text: str = Field(min_length=1, max_length=500)
    caller: str = Field(default="app", max_length=40)
    shipper: str = Field(default="Caller", max_length=80)
    phone: str | None = Field(default=None, pattern=PHONE_RE)
    channel: str = Field(default="app", pattern="^(app|sms|ivr|whatsapp)$")


class CorrectIn(BaseModel):
    caller: str = Field(default="app", max_length=40)
    goods: str | None = Field(default=None, max_length=40)
    kg: int | None = Field(default=None, gt=0, le=5000)
    village: str | None = Field(default=None, max_length=60)
    window: str | None = Field(default=None, max_length=40)


class ReplyIn(BaseModel):
    text: str = Field(min_length=1, max_length=200)
    caller: str = Field(default="app", max_length=40)


class OfferAction(BaseModel):
    vehicle_id: str


class VehicleIn(BaseModel):
    owner: str = Field(min_length=1, max_length=80)
    type: str = Field(min_length=1, max_length=40)
    reg: str = Field(min_length=4, max_length=20)
    cap: int = Field(gt=100, le=10000)
    base: str
    phone: str | None = Field(default=None, pattern=PHONE_RE)
    lang: str = Field(default="hi", pattern="^(hi|pa|en)$")


class SmsIn(BaseModel):
    sender: str = Field(min_length=3, max_length=20)
    body: str = Field(min_length=1, max_length=500)


class SmsSendIn(BaseModel):
    to: str = Field(pattern=PHONE_RE)
    body: str = Field(min_length=1, max_length=480)


# ---------- routes ----------
@app.get("/api/health")
def health() -> dict:
    return {"ok": True, "solver": planner.solver, "trips": len(planner.plan.get("trips", []))}


@app.get("/api/district")
def district() -> dict:
    d = planner.plan["district"]
    return {"key": d.key, "name": d.name, "mandi": d.mandi, "home": d.home, "samples": d.samples, "villages": d.villages,
            "windows": d.windows, "vehicles": [v.to_dict() for v in d.vehicles], "available": District.available(),
            # the demo tariff the prices come from, so the app can explain them with the real numbers
            "tariff": {"fixed": FIXED, "per_km": PER_KM, "premium": PREMIUM, "fee": FEE, "max_of_solo": MAX_OF_SOLO,
                       "backhaul_rate": BACKHAUL_RATE}}


@app.post("/api/district/{key}")
def select_district(key: str) -> dict:
    if key not in District.available():
        raise HTTPException(404, f"No district {key}; available: {District.available()}")
    planner.key = key
    planner.replan()
    store.log("district", f"Switched to {planner.plan['district'].name}")
    return district()


@app.get("/api/bookings")
def bookings() -> list[dict]:
    return [r.to_dict() for r in planner.plan["district"].requests]


def _create_booking(shipper: str, goods: str, kg: int, village: str, window: str, perishable: bool,
                    phone: str | None = None, lang: str | None = None) -> dict:
    d = planner.plan["district"]
    if village not in d.villages or village == d.mandi:
        raise HTTPException(422, f"Unknown village {village}")
    if window not in d.windows:
        raise HTTPException(422, f"Unknown window {window}")
    bid = f"A{int(time.time() * 1000) % 10_000_000}"
    b = {**Load(bid, shipper, goods, kg, village, d.mandi, window, perishable, "out").to_dict(), "district": planner.key}
    if phone:
        b["phone"], b["lang"] = phone, lang or "hi"
    store.add_booking(b)
    store.log("booking", f"{shipper} booked {kg} kg {goods} from {village}", window)
    planner.replan()
    _offer_new()
    return b


def _booking_result(bid: str) -> dict:
    for t in planner.plan["trips"]:
        for s in t.shares:
            if s["id"] == bid:
                return {"booking_id": bid, "trip": trip_json(t, planner.plan["district"])}
    return {"booking_id": bid, "trip": None,
            "note": "No pooled vehicle can take this load in this window yet. It is saved, but no vehicle has been booked."}


def _hhmm(minute: int) -> str:
    h, m = divmod(int(minute), 60)
    return f"{h % 12 or 12}:{m:02d} {'AM' if h < 12 else 'PM'}"


def _when(window: str) -> str:
    return window.replace("Tomorrow ", "tomorrow ").replace("Today ", "today ")


def _contacts() -> tuple[dict, dict]:
    """booking id -> (phone, lang) and vehicle id -> (phone, lang), from what callers and transporters gave us."""
    b = {x["id"]: (x["phone"], x.get("lang", "hi")) for x in store.bookings() if x.get("phone")}
    v = {x["id"]: (x["phone"], x.get("lang", "hi")) for x in store.vehicles() if x.get("phone")}
    return b, v


def _notify(phone: str | None, kind: str, lang: str, **kw) -> dict | None:
    """Best effort: an SMS that fails is logged with Twilio's error and never breaks the booking flow."""
    if not phone or not sms.status()["configured"]:
        return None
    body = sms.render(kind, lang, **kw)
    try:
        r = sms.send(phone, body)
        store.log("sms", f"{kind} SMS to {sms.mask(phone)}", f"{r['status']} \u00B7 {r['segments']} segment(s)")
        return r
    except sms.SmsError as e:
        store.log("sms", f"{kind} SMS to {sms.mask(phone)} failed", f"{e.code or ''} {e}".strip())
        return {"error": str(e), "code": e.code}


def _notify_shippers(t: Trip, kind: str, **extra) -> int:
    bphone, _ = _contacts()
    d = planner.plan["district"]
    tj = trip_json(t, d)
    times = {x["village"]: x["minute"] for x in tj["pickup_times"]}
    v = planner.offered_to(t) or t.vehicle
    sent = 0
    for s in t.shares:
        if s["id"] in bphone:
            phone, lang = bphone[s["id"]]
            _notify(phone, kind, lang, trip=t.id, reg=v.reg, owner=v.owner, village=s["from"],
                    time=_hhmm(times.get(s["from"], 0)), when=_when(t.window), **extra)
            sent += 1
    return sent


_offers_sent: set = set()  # (vehicle, window, loads): each distinct offer is texted once, not on every re-plan


def _offer_sms(t: Trip) -> None:
    v = planner.offered_to(t)
    if v is None:
        return
    key = (v.id, t.window, frozenset(r.id for r in t.reqs))
    if key in _offers_sent:
        return
    _, vphone = _contacts()
    if v.id in vphone:
        _offers_sent.add(key)
        phone, lang = vphone[v.id]
        _notify(phone, "offer", lang, trip=t.id, stops=" > ".join(t.stops), mandi=planner.plan["district"].mandi,
                when=_when(t.window), out_kg=t.out_load, back_kg=t.back_load, fare=sms.rs(t.fare))


def _offer_new() -> None:
    """After a re-plan, text every transporter who has a new offer."""
    for t in planner.plan["trips"]:
        if planner.status.get(t.id) == "offered":
            _offer_sms(t)


@app.post("/api/bookings", status_code=201)
def create_booking(b: BookingIn) -> dict:
    perishable = b.perishable if b.perishable is not None else b.goods in nlu.PERISHABLE
    booking = _create_booking(b.shipper, b.goods, b.kg, b.village, b.window, perishable)
    return _booking_result(booking["id"])


DRAFT_SECONDS = 15 * 60  # an unfinished voice booking older than this is forgotten
ASK_LIMIT = 3  # after asking for the same detail this often, show what was heard and let the farmer pick it


def _keep_draft(caller: str, p: dict, base: dict, asked: dict) -> dict:
    """Save this caller's booking so far (complete ones wait for a yes) and say what comes next."""
    stuck = None
    if p["missing"]:
        k = p["missing"][0]
        asked = {**asked, k: asked.get(k, 0) + 1}
        stuck = k if asked[k] >= ASK_LIMIT else None
    store.set_pending(caller, {**base, "parsed": p, "at": time.time(), "asked": asked})
    return {**p, "say": nlu.readback(p), "stuck": stuck}


@app.post("/api/voice/parse")
def voice_parse(v: VoiceIn) -> dict:
    """Transcript in, slots and a read-back out. Each turn adds to what the same caller said in the last few
    minutes, so "cauliflower" and then "4 quintal" make one booking. A complete booking waits for a yes."""
    d = planner.plan["district"]
    p = nlu.parse(v.text, d)
    prev = store.get_pending(v.caller)
    if prev and time.time() - prev.get("at", 0) < DRAFT_SECONDS:
        p = nlu.merge(prev["parsed"], p, d)
    else:
        prev = None
    return _keep_draft(v.caller, p, {"shipper": v.shipper, "phone": v.phone, "channel": v.channel}, prev.get("asked", {}) if prev else {})


@app.post("/api/voice/correct")
def voice_correct(c: CorrectIn) -> dict:
    """The farmer picked or typed what the speech model missed or guessed. The booking still waits for their yes."""
    pending = store.get_pending(c.caller)
    if not pending:
        raise HTTPException(404, "Nothing waiting for confirmation from this caller")
    p, d = pending["parsed"], planner.plan["district"]
    if c.goods is not None and c.goods not in nlu.GOODS:
        raise HTTPException(422, f"Unknown goods {c.goods}")
    if c.village is not None and (c.village not in d.villages or c.village == d.mandi):
        raise HTTPException(422, f"Unknown village {c.village}")
    if c.window is not None and c.window not in d.windows:
        raise HTTPException(422, f"Unknown window {c.window}")
    slots = {k: dict(x) for k, x in p["slots"].items()}
    if c.goods is not None:
        slots["goods"] = {"value": c.goods, "conf": 1.0}
    if c.kg is not None:
        slots["kg"] = {"value": c.kg, "conf": 1.0, "said": f"{c.kg} kg"}
    if c.village is not None:
        slots["from"] = {"value": c.village, "conf": 1.0}
    if c.window is not None:
        slots["window"] = {**slots["window"], "value": c.window, "conf": 1.0}
    base = {k: v for k, v in pending.items() if k not in ("parsed", "at", "asked")}
    return _keep_draft(c.caller, nlu.finish(p["text"], p["lang"], slots), base, {})


@app.get("/api/voice/status")
def voice_status() -> dict:
    return {"models": asr.available(), "languages": list(asr.SUPPORTED)}


@app.post("/api/voice/audio")
def voice_audio(audio: UploadFile = File(...), caller: str = Form("app", max_length=40),
                shipper: str = Form("Caller", max_length=80), lang: str | None = Form(None)) -> dict:
    """A recorded voice note: speech model -> transcript -> booking slots and read-back (same as /api/voice/parse).
    lang is optional: the app sends the language the user picked; otherwise we use what this caller spoke last
    time, and only detect it from the audio for a first-time caller."""
    data = audio.file.read(MAX_AUDIO_BYTES + 1)
    if len(data) > MAX_AUDIO_BYTES:
        raise HTTPException(413, "Voice note is too long")
    if not any(asr.available().values()):
        raise HTTPException(503, "Speech model not installed on this server")
    known = lang if lang in asr.SUPPORTED else store.caller_lang(caller)
    try:
        heard = asr.transcribe(data, planner.plan["district"], known)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    except Exception as e:  # undecodable audio
        raise HTTPException(422, f"Could not read this recording: {type(e).__name__}") from e
    store.set_caller_lang(caller, heard["lang"])
    if not heard["text"]:  # heard nothing: repeat the last question instead of starting over
        prev = store.get_pending(caller)
        if prev and time.time() - prev.get("at", 0) < DRAFT_SECONDS:
            return {"asr": heard, **prev["parsed"], "say": nlu.readback(prev["parsed"]), "stuck": None}
        return {"asr": heard, "complete": False, "missing": ["goods", "kg", "from"], "say": nlu.ASK.get(heard["lang"], nlu.ASK["en"])["goods"]}
    return {"asr": {k: v for k, v in heard.items() if k != "hint"}, **voice_parse(VoiceIn(text=heard["text"][:500], caller=caller, shipper=shipper))}


@app.post("/api/voice/reply")
def voice_reply(r: ReplyIn) -> dict:
    pending = store.get_pending(r.caller)
    if not pending:
        raise HTTPException(404, "Nothing waiting for confirmation from this caller")
    it = nlu.intent(r.text)
    if it is None:
        return {"intent": None, "say": nlu.readback(pending["parsed"])}
    if it == "yes" and not pending["parsed"]["complete"]:  # "ok, 4 quintal" mid-booking is an answer, not a yes
        return voice_parse(VoiceIn(text=r.text, caller=r.caller, shipper=pending["shipper"], phone=pending.get("phone"),
                                   channel=pending.get("channel", "app")))
    store.pop_pending(r.caller)
    if it == "no":
        lang = pending["parsed"]["lang"]
        again = {"hi": "Theek hai, phir se boliye.", "pa": "Theek aa, pher bolo.", "en": "Okay, please say it again."}
        return {"intent": "no", "say": again.get(lang, again["en"])}
    s = pending["parsed"]["slots"]
    lang = pending["parsed"]["lang"]
    b = _create_booking(pending["shipper"], s["goods"]["value"], s["kg"]["value"], s["from"]["value"], s["window"]["value"],
                        pending["parsed"]["perishable"], pending.get("phone"), lang)
    res = _booking_result(b["id"])
    t = res["trip"]
    if t:
        me = next(x for x in t["shares"] if x["id"] == b["id"])
        say = (f"Booked. {t['vehicle']['owner']}'s {t['vehicle']['type'].lower()} {t['vehicle']['reg']}. "
               f"Your share Rs {round(me['pays'])} instead of Rs {round(me['solo'])}.")
        text = sms.render("booked", lang, kg=me["kg"], goods=me["goods"], village=me["from"], when=_when(t["window"]),
                          pays=sms.rs(me["pays"]), solo=sms.rs(me["solo"]))
    else:
        say = "Saved, but no pooled vehicle can take this load in this window yet. No vehicle is booked; try the other time."
        text = sms.render("no_vehicle", lang, when=_when(s["window"]["value"]))
    if pending.get("channel") == "ivr":  # a phone call ends with the details in an SMS
        res["sms"] = _notify(pending.get("phone"), "booked" if t else "no_vehicle", lang,
                             **({"kg": me["kg"], "goods": me["goods"], "village": me["from"], "when": _when(t["window"]),
                                 "pays": sms.rs(me["pays"]), "solo": sms.rs(me["solo"])} if t else {"when": _when(s["window"]["value"])}))
    return {"intent": "yes", "say": say, "sms_text": text, **res}


@app.post("/api/sms/inbound")
def sms_inbound(m: SmsIn) -> dict:
    """Mock SMS gateway webhook: a booking message, or a yes/no reply to the last read-back."""
    if store.get_pending(m.sender) and nlu.intent(m.body):
        return voice_reply(ReplyIn(text=m.body, caller=m.sender))
    phone = m.sender if re.match(PHONE_RE, m.sender) else None
    return voice_parse(VoiceIn(text=m.body, caller=m.sender, shipper=f"SMS {m.sender[-4:]}", phone=phone, channel="sms"))


@app.get("/api/sms/status")
def sms_status() -> dict:
    return {**sms.status(), "validate_webhooks": VALIDATE_TWILIO, "public_url_set": bool(PUBLIC_URL)}


@app.post("/api/sms/send")
def sms_send(m: SmsSendIn) -> dict:
    """Send one SMS (for testing the gateway). Only allowed with Twilio test credentials, unless explicitly enabled."""
    st = sms.status()
    if not st["configured"]:
        raise HTTPException(503, f"SMS not configured: {st['problem']}")
    if not st["test_mode"] and os.environ.get("SAATHGAADI_ALLOW_SMS_SEND") != "1":
        raise HTTPException(403, "Free-form sending is only enabled in Twilio test mode")
    try:
        r = sms.send(m.to, m.body)
    except sms.SmsError as e:
        raise HTTPException(502, {"error": str(e), "twilio_code": e.code}) from e
    store.log("sms", f"test SMS to {sms.mask(m.to)}", r["status"])
    return r


@app.get("/api/sms/log")
def sms_log(limit: int = 50) -> list[dict]:
    return [e for e in store.events(200) if e["kind"] == "sms"][: min(limit, 200)]


def _transporter_reply(sender: str, body: str) -> str | None:
    """'YES T3' / 'NO T3' from an onboarded transporter's phone."""
    m = re.match(r"^\s*(yes|haan|haanji|aho|no|nahi)\s+(t\d+)\s*$", body.strip(), re.I)
    if not m:
        return None
    _, vphone = _contacts()
    vid = next((k for k, (ph, _) in vphone.items() if ph == sender), None)
    if vid is None:
        return None
    tid = m.group(2).upper()
    action = "accept" if m.group(1).lower() in ("yes", "haan", "haanji", "aho") else "skip"
    try:
        offer_action(tid, action, OfferAction(vehicle_id=vid))
    except HTTPException as e:
        return f"SaathGaadi: could not {action} {tid}: {e.detail}"
    return f"SaathGaadi: {tid} {'accepted. Shippers are being told.' if action == 'accept' else 'passed to the next vehicle.'}"


@app.post("/api/sms/twilio")
async def twilio_webhook(request: Request) -> Response:
    """Twilio calls this for every SMS to our number. We check Twilio's signature, then book, confirm or
    handle a transporter's YES/NO, and answer with TwiML (Twilio sends our reply back as an SMS)."""
    form = await request.form()
    params = {k: str(v) for k, v in form.items()}
    url = (PUBLIC_URL + request.url.path + (f"?{request.url.query}" if request.url.query else "")) if PUBLIC_URL else str(request.url)
    if VALIDATE_TWILIO and not sms.verify(url, params, request.headers.get("X-Twilio-Signature")):
        store.log("sms", "rejected inbound SMS", "bad or missing Twilio signature")
        return Response(status_code=403, content="invalid signature")
    sender, body = params.get("From", ""), params.get("Body", "").strip()[:500]
    if not sender or not body:
        return Response(sms.twiml(None), media_type="application/xml")
    store.log("sms", f"SMS from {sms.mask(sender)}", f"{len(body)} chars")
    reply = await run_in_threadpool(_transporter_reply, sender, body)
    if reply is None:
        if body.upper() in ("STOP", "UNSUBSCRIBE"):
            reply = None  # Twilio handles STOP itself; we just do not answer
        elif store.get_pending(sender) and nlu.intent(body):
            res = await run_in_threadpool(voice_reply, ReplyIn(text=body, caller=sender[:40]))
            reply = res.get("sms_text") or res["say"]
        else:
            phone = sender if re.match(PHONE_RE, sender) else None
            res = await run_in_threadpool(voice_parse, VoiceIn(text=body, caller=sender[:40], shipper=f"SMS {sender[-4:]}",
                                                               phone=phone, channel="sms"))
            reply = res["say"]
    return Response(sms.twiml(reply), media_type="application/xml")


@app.post("/api/ivr/inbound")
def ivr_inbound(m: SmsIn) -> dict:
    """Mock IVR webhook: the telephony provider sends the call's transcript; we answer with what to say."""
    if store.get_pending(m.sender) and nlu.intent(m.body):
        res = voice_reply(ReplyIn(text=m.body, caller=m.sender))
    else:
        phone = m.sender if re.match(PHONE_RE, m.sender) else None
        res = voice_parse(VoiceIn(text=m.body, caller=m.sender, shipper=f"Call {m.sender[-4:]}", phone=phone, channel="ivr"))
    return {"action": "say_and_listen" if res.get("intent") != "yes" else "say_and_hangup", "say": res["say"], "data": res}


@app.post("/api/pool")
def pool(solver: str = "ortools", seconds: float = SOLVE_SECONDS) -> dict:
    if solver not in SOLVERS:
        raise HTTPException(422, f"solver must be one of {sorted(SOLVERS)}")
    planner.replan(solver, min(max(seconds, 0.5), 30))
    _offer_new()
    store.log("pool", f"Re-planned with {solver}", f"{len(planner.plan['trips'])} trips")
    return summary_json()


@app.get("/api/qubo")
def qubo_export(window: str | None = None, full: bool = False) -> dict:
    """The load-clustering QUBO for one pickup window, in the plain form a quantum annealer accepts
    (linear and quadratic coefficients over binary variables). full=true includes every coefficient."""
    d = planner.plan["district"]
    w = window or next(iter(d.windows))
    loads = [r for r in d.requests if r.window == w]
    if not loads:
        raise HTTPException(404, f"No loads in window {w}")
    q, var, coef = qubo.build(d, w, loads, d.vehicles, make_router(d))
    names = {i: f"x[{loads[li].id},{d.vehicles[k].id}]" for (li, k), i in var.items()}
    names.update({i: f"slack[{d.vehicles[k].id},{b}]" for (k, b), i in coef["slack"].items()})
    nz = [(i, j) for i in range(q.n) for j in range(i, q.n) if q.Q[i, j] != 0]
    out = {"window": w, "loads": len(loads), "variables": q.n, "assignment_variables": len(var),
           "slack_variables": len(coef["slack"]), "quadratic_terms": sum(1 for i, j in nz if i != j), "offset": q.offset}
    if full:
        out["linear"] = {names[i]: q.Q[i, i] for i in range(q.n) if q.Q[i, i] != 0}
        out["quadratic"] = [[names[i], names[j], q.Q[i, j]] for i, j in nz if i != j]
    return out


@app.get("/api/metrics")
def metrics() -> dict:
    return summary_json()


@app.get("/api/trips")
def trips() -> list[dict]:
    d = planner.plan["district"]
    return [trip_json(t, d) for t in planner.plan["trips"]]


@app.get("/api/trips/{tid}")
def trip(tid: str) -> dict:
    return trip_json(planner.trip(tid), planner.plan["district"])


@app.get("/api/bookings/{bid}/trip")
def booking_trip(bid: str) -> dict:
    return _booking_result(bid)


@app.get("/api/transporters/{vid}/offers")
def offers(vid: str) -> list[dict]:
    d = planner.plan["district"]
    out = []
    for t in planner.plan["trips"]:
        v = planner.offered_to(t)
        if v and v.id == vid:
            out.append(trip_json(t, d))
    return out


@app.post("/api/trips/{tid}/{action}")
def offer_action(tid: str, action: str, a: OfferAction) -> dict:
    t = planner.trip(tid)
    v = planner.offered_to(t)
    if v is None or v.id != a.vehicle_id:
        raise HTTPException(409, "This trip is not offered to that vehicle")
    st = planner.status[tid]
    if action == "accept" and st == "offered":
        planner.status[tid] = "accepted"
        told = _notify_shippers(t, "confirmed")
        n = len(t.reqs)
        store.log("offer", f"{v.owner} accepted {tid}",
                  f"{n} shippers notified" + (f", {told} by SMS" if told else " in the app"))
    elif action in ("skip", "cancel") and (st == "offered" or (action == "cancel" and st == "accepted")):
        planner.offer_idx[tid] += 1
        nxt = planner.offered_to(t)
        planner.status[tid] = "offered" if nxt else "needs_vehicle"
        store.log("offer", f"{v.owner} {'skipped' if action == 'skip' else 'cancelled'} {tid}",
                  f"Re-offered to {nxt.owner} ({nxt.reg})" if nxt else "No vehicle left in queue: trip needs a vehicle")
        if nxt:
            _offer_sms(t)
            if action == "cancel":
                _notify_shippers(t, "reassigned")
    else:
        raise HTTPException(409, f"Cannot {action} a trip that is {st}")
    return trip_json(t, planner.plan["district"])


@app.post("/api/transporters", status_code=201)
def onboard(v: VehicleIn) -> dict:
    d = planner.plan["district"]
    if v.base not in d.villages:
        raise HTTPException(422, f"Unknown village {v.base}")
    vid = f"X{int(time.time() * 1000) % 10_000_000}"
    veh = Vehicle(vid, v.owner, v.type, v.reg, v.cap, v.base).to_dict()
    store.add_vehicle({**veh, "district": planner.key, **({"phone": v.phone, "lang": v.lang} if v.phone else {})})
    store.log("onboard", f"{v.owner} joined with a {v.type.lower()} ({v.cap} kg)", v.base)
    planner.replan()
    _offer_new()
    return veh


@app.get("/api/events")
def events(limit: int = 50) -> list[dict]:
    return store.events(min(limit, 200))


@app.post("/api/reset")
def reset() -> dict:
    """Back to the demo state: no extra bookings or vehicles, default district, OR-Tools."""
    store.reset()
    _offers_sent.clear()
    planner.key = DISTRICT
    planner.replan("ortools", keep_status=False)
    return {"ok": True, "district": planner.key, "solver": planner.solver}


LOOPBACK = {"127.0.0.1", "::1", "localhost"}
PROXY_HEADERS = ("x-forwarded-for", "x-forwarded-host", "forwarded", "cf-connecting-ip", "x-real-ip")


@app.post("/api/demo/reset")
def demo_reset(request: Request) -> dict:
    """The presenter's reset button. Only for a browser on this same machine: refused in public mode, through a
    tunnel or proxy, or from any other client. /api/reset and the public-mode guard are unchanged."""
    h = request.headers.get("host") or ""
    host = h[1:h.find("]")] if h.startswith("[") else h.rsplit(":", 1)[0]  # "[::1]:8010" -> "::1", "127.0.0.1:8010" -> "127.0.0.1"
    client = request.client.host if request.client else ""
    if PUBLIC or any(h in request.headers for h in PROXY_HEADERS) or client not in LOOPBACK or host not in LOOPBACK:
        raise HTTPException(403, "Demo reset only works from a browser on the demo laptop (localhost)")
    return reset()


# ---------- farmer view: bookings with their status, recurring orders, split ----------
def _today() -> date:
    return date.today()


def _booking_view(b: dict) -> dict:
    """A booking as the farmer sees it: where it is in the plan and what it costs."""
    d = planner.plan["district"]
    view = {k: b.get(k) for k in ("id", "shipper", "goods", "kg", "from", "to", "window", "perishable", "recurring", "date", "split_of")}
    max_cap = max(v.cap for v in d.vehicles)
    for t in planner.plan["trips"]:
        s = next((x for x in t.shares if x["id"] == b["id"]), None)
        if s is None:
            continue
        tj = trip_json(t, d)
        times = {x["village"]: x["minute"] for x in tj["pickup_times"]}
        return {**view, "state": tj["status"], "trip": {
            "id": t.id, "status": tj["status"], "vehicle": tj["vehicle"], "pickup_minute": times.get(b["from"]),
            "arrive_minute": tj["arrive_mandi_minute"], "neighbours": len(t.reqs) - 1, "out_load": t.out_load, "fill": tj["fill"],
            "pays": round(s["pays"]), "solo": round(s["solo"]), "saves": round(s["saves"]), "share": round(s["share"], 3),
            "capped": s["capped"], "subsidy": tj["subsidy"]}}
    return {**view, "state": "unplanned", "trip": None, "max_cap": max_cap, "too_big": b["kg"] > max_cap}


def _order_view(o: dict) -> dict:
    booked = {b["id"] for b in store.bookings()}
    return {**o, "upcoming": recurring.upcoming(o, _today(), booked)}


@app.get("/api/farmer")
def farmer(name: str) -> dict:
    """Everything the farmer dashboard shows for one (demo) farmer in the current district."""
    mine = [b for b in store.bookings() if b.get("shipper") == name and b.get("district") == planner.key]
    orders = [o for o in store.recurring() if o.get("farmer") == name and o.get("district") == planner.key and o["status"] != "cancelled"]
    return {"name": name, "today": _today().isoformat(), "bookings": [_booking_view(b) for b in mine],
            "recurring": [_order_view(o) for o in orders]}


class RecurringIn(BaseModel):
    farmer: str = Field(min_length=1, max_length=80)
    goods: str = Field(min_length=1, max_length=60)
    kg: int = Field(gt=0, le=5000)
    village: str
    window: str
    days: list[int] = Field(min_length=1, max_length=7)
    perishable: bool | None = None


def _check_place(village: str, window: str) -> None:
    d = planner.plan["district"]
    if village not in d.villages or village == d.mandi:
        raise HTTPException(422, f"Unknown village {village}")
    if window not in d.windows:
        raise HTTPException(422, f"Unknown window {window}")


def _sync_recurring(o: dict) -> None:
    """Make the planner hold exactly the booking this order needs now (tomorrow's, or none), then re-plan.
    The booking id is fixed per date, so this never duplicates a booking."""
    want = recurring.wanted_booking(o, _today())
    for b in store.bookings():
        if b.get("recurring") == o["id"] and b["id"] != want:
            store.delete_booking(b["id"])
    if want:
        d = planner.plan["district"]
        b = Load(want, o["farmer"], o["goods"], o["kg"], o["village"], d.mandi, o["window"], o["perishable"], "out").to_dict()
        store.add_booking({**b, "district": o["district"], "recurring": o["id"], "date": (_today() + timedelta(days=1)).isoformat()})
    planner.replan()
    _offer_new()


def _order_fields(r: RecurringIn) -> dict:
    if any(not 0 <= x <= 6 for x in r.days):
        raise HTTPException(422, "days are 0 (Monday) to 6 (Sunday)")
    _check_place(r.village, r.window)
    return {"farmer": r.farmer, "goods": r.goods, "kg": r.kg, "village": r.village, "window": r.window,
            "days": sorted(set(r.days)), "perishable": r.perishable if r.perishable is not None else r.goods in nlu.PERISHABLE}


@app.post("/api/recurring", status_code=201)
def create_recurring(r: RecurringIn) -> dict:
    o = {"id": f"RO{int(time.time() * 1000) % 10_000_000}", **_order_fields(r), "status": "active", "district": planner.key}
    store.put_recurring(o)
    store.log("recurring", f"{o['farmer']} set up a repeat order: {o['kg']} kg {o['goods']} from {o['village']}", o["window"])
    _sync_recurring(o)
    return _order_view(o)


def _order(oid: str) -> dict:
    o = store.get_recurring(oid)
    if not o or o["status"] == "cancelled":
        raise HTTPException(404, f"No recurring order {oid}")
    return o


@app.put("/api/recurring/{oid}")
def edit_recurring(oid: str, r: RecurringIn) -> dict:
    o = {**_order(oid), **_order_fields(r)}
    store.put_recurring(o)
    store.log("recurring", f"{o['farmer']} edited repeat order {oid}", f"{o['kg']} kg {o['goods']}")
    _sync_recurring(o)
    return _order_view(o)


@app.post("/api/recurring/{oid}/{action}")
def recurring_action(oid: str, action: str) -> dict:
    o = _order(oid)
    new = {"pause": "paused", "resume": "active", "cancel": "cancelled"}.get(action)
    if new is None:
        raise HTTPException(422, "action is pause, resume or cancel")
    o["status"] = new
    store.put_recurring(o)
    store.log("recurring", f"{o['farmer']} {new} repeat order {oid}")
    _sync_recurring(o)
    return _order_view(o)


class SplitIn(BaseModel):
    parts: list[int] = Field(min_length=2, max_length=2)


def _splittable(bid: str) -> tuple[dict, int]:
    b = store.booking(bid)
    if not b or b.get("district") != planner.key:
        raise HTTPException(404, "Only a booking made in the app can be split")
    if b.get("recurring"):
        raise HTTPException(409, "This comes from a recurring order: edit the order's quantity instead")
    return b, max(v.cap for v in planner.plan["district"].vehicles)


@app.post("/api/bookings/{bid}/split/preview")
def split_preview(bid: str) -> dict:
    """What a two-part split would look like. Plans a copy of the district: the live plan and the booking are
    not touched until the farmer confirms."""
    b, max_cap = _splittable(bid)
    first = -(-b["kg"] // 2)
    out = {"booking_id": bid, "kg": b["kg"], "max_cap": max_cap, "feasible": False, "parts": []}
    if first > max_cap:
        return {**out, "reason": "Even split in two, each part is bigger than the largest vehicle."}
    parts = [first, b["kg"] - first]
    d = planner.district()
    keep = [r for r in d.requests if r.id != bid]
    ids = [f"{bid}-{i + 1}" for i in range(2)]
    d.requests = keep + [Load(i, b["shipper"], b["goods"], kg, b["from"], b["to"], b["window"], bool(b.get("perishable")), "out")
                         for i, kg in zip(ids, parts)]
    res = SOLVERS[planner.solver](d, SOLVE_SECONDS)
    for i, kg in zip(ids, parts):
        t = next((t for t in res["trips"] if any(r.id == i for r in t.reqs)), None)
        if t is None:
            out["parts"].append({"kg": kg, "trip": None})
            continue
        s = next(x for x in t.shares if x["id"] == i)
        times = dict((v, m) for v, m in schedule(d, t)["times"])
        out["parts"].append({"kg": kg, "trip": {"vehicle": t.vehicle.to_dict(), "pickup_minute": round(times[b["from"]]),
                                                "pays": round(s["pays"]), "solo": round(s["solo"])}})
    out["feasible"] = all(p["trip"] for p in out["parts"])
    if not out["feasible"]:
        out["reason"] = "No pooled vehicles are free for both parts in this window."
    return out


@app.post("/api/bookings/{bid}/split/confirm")
def split_confirm(bid: str, s: SplitIn) -> dict:
    """The farmer accepted the split: the booking becomes two bookings, then the plan is redone."""
    b, max_cap = _splittable(bid)
    if sum(s.parts) != b["kg"] or any(p <= 0 or p > max_cap for p in s.parts):
        raise HTTPException(422, f"Parts must add up to {b['kg']} kg and each fit a vehicle ({max_cap} kg)")
    new = [{**b, "id": f"{bid}-{i + 1}", "kg": kg, "split_of": bid} for i, kg in enumerate(s.parts)]
    for x in new:  # add the parts before removing the original, so nothing is lost if this stops halfway
        store.add_booking(x)
    store.delete_booking(bid)
    store.log("booking", f"{b['shipper']} split {b['kg']} kg {b['goods']} into {s.parts[0]} + {s.parts[1]} kg", b["window"])
    planner.replan()
    _offer_new()
    return {"bookings": [_booking_view(x) for x in new]}


if WEB.exists():
    app.mount("/", StaticFiles(directory=str(WEB), html=True), name="web")
