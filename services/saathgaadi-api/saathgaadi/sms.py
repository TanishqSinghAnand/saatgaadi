"""SMS through Twilio: send booking confirmations, trip offers and updates; verify inbound webhooks.

Credentials come from environment variables or services/saathgaadi-api/.env (never committed):
TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_FROM_NUMBER.
With Twilio *test* credentials every call behaves like the live API but no SMS is sent and nothing is charged;
the sender must then be Twilio's test number +15005550006.

Messages are kept in plain Latin letters (romanised Hindi / Punjabi) so they fit the cheaper GSM-7
encoding: 160 characters per SMS segment instead of 70 for Devanagari or Gurmukhi.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import os
import re
from pathlib import Path

import httpx

ENV_FILE = Path(__file__).resolve().parents[1] / ".env"
API = "https://api.twilio.com/2010-04-01"
TEST_FROM = "+15005550006"
GSM7 = set("@£$¥èéùìòÇ\nØø\rÅåΔ_ΦΓΛΩΠΨΣΘΞÆæßÉ !\"#¤%&'()*+,-./0123456789:;<=>?¡ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÑÜ§¿abcdefghijklmnopqrstuvwxyzäöñüà")


def _load_env() -> dict:
    vals = {}
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text(encoding="utf-8-sig").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                vals[k.strip()] = v.strip().strip('"').strip("'")
    return vals


def config() -> dict:
    env = _load_env()
    get = lambda k, d="": os.environ.get(k) or env.get(k, d)  # noqa: E731
    sid, token = get("TWILIO_ACCOUNT_SID"), get("TWILIO_AUTH_TOKEN")
    return {"sid": sid, "token": token, "from": get("TWILIO_FROM_NUMBER", TEST_FROM),
            "ok": bool(re.fullmatch(r"AC[0-9a-fA-F]{32}", sid or "")) and bool(token),
            "problem": None if re.fullmatch(r"AC[0-9a-fA-F]{32}", sid or "") else
            ("TWILIO_ACCOUNT_SID must start with AC (it looks like a User SID)" if (sid or "").startswith("US")
             else "TWILIO_ACCOUNT_SID missing or malformed")}


def status() -> dict:
    """Safe to show: whether SMS is configured, never the secrets."""
    c = config()
    return {"configured": c["ok"], "problem": None if c["ok"] else c["problem"], "from": c["from"],
            "test_mode": c["from"] == TEST_FROM}


def segments(body: str) -> dict:
    """How many SMS this text costs: GSM-7 is 160 chars (153 per part when split); anything else 70 (67)."""
    gsm = all(ch in GSM7 for ch in body)
    single, multi = (160, 153) if gsm else (70, 67)
    n = 1 if len(body) <= single else -(-len(body) // multi)
    return {"encoding": "GSM-7" if gsm else "UCS-2", "chars": len(body), "segments": n}


def mask(number: str) -> str:
    """Phone numbers are personal data: logs and events only keep the last four digits."""
    digits = re.sub(r"\D", "", number or "")
    return ("+" if (number or "").startswith("+") else "") + "x" * max(0, len(digits) - 4) + digits[-4:]


class SmsError(RuntimeError):
    def __init__(self, message: str, code: int | None = None, status: int | None = None):
        super().__init__(message)
        self.code, self.status = code, status


def send(to: str, body: str, client: httpx.Client | None = None) -> dict:
    """Send one SMS. Returns Twilio's message sid and status. Raises SmsError with Twilio's error code."""
    c = config()
    if not c["ok"]:
        raise SmsError(f"SMS not configured: {c['problem']}")
    own = client is None
    client = client or httpx.Client(timeout=15)
    try:
        r = client.post(f"{API}/Accounts/{c['sid']}/Messages.json", auth=(c["sid"], c["token"]),
                        data={"To": to, "From": c["from"], "Body": body})
    except httpx.HTTPError as e:
        raise SmsError(f"Could not reach Twilio: {type(e).__name__}") from e
    finally:
        if own:
            client.close()
    j = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    if r.status_code >= 400:
        raise SmsError(j.get("message", f"Twilio error {r.status_code}"), j.get("code"), r.status_code)
    return {"sid": j.get("sid"), "status": j.get("status"), "to": mask(to), **segments(body)}


def signature(url: str, params: dict, token: str) -> str:
    """Twilio's X-Twilio-Signature: base64(HMAC-SHA1(token, url + each POST param name+value, sorted by name))."""
    data = url + "".join(k + str(params[k]) for k in sorted(params))
    return base64.b64encode(hmac.new(token.encode(), data.encode(), hashlib.sha1).digest()).decode()


def verify(url: str, params: dict, sig: str | None, token: str | None = None) -> bool:
    token = token or config()["token"]
    if not token or not sig:
        return False
    return hmac.compare_digest(signature(url, params, token), sig)


def twiml(message: str | None) -> str:
    """Reply to an inbound SMS (Twilio reads this XML and sends it back to the farmer)."""
    if not message:
        return '<?xml version="1.0" encoding="UTF-8"?><Response/>'
    esc = message.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return f'<?xml version="1.0" encoding="UTF-8"?><Response><Message>{esc}</Message></Response>'


# ---- message templates (romanised, GSM-7 friendly) ----
def rs(n: float) -> str:
    return f"Rs {round(n):,}"


TEMPLATES = {
    "booked": {
        "en": "SaathGaadi: booked {kg} kg {goods} from {village}, {when}. Your share {pays} (solo trip {solo}). We SMS the vehicle once a driver accepts.",
        "hi": "SaathGaadi: {village} se {kg} kg {goods} book, {when}. Aapka hissa {pays} (akele {solo}). Driver haan kahe to gaadi ka SMS aayega.",
        "pa": "SaathGaadi: {village} ton {kg} kg {goods} book, {when}. Tuhada hissa {pays} (kalle {solo}). Driver haan kahe tan gaddi da SMS aavega.",
    },
    "confirmed": {
        "en": "SaathGaadi trip {trip} confirmed: {reg} ({owner}) picks up at {village} around {time}, {when}.",
        "hi": "SaathGaadi trip {trip} pakki: {reg} ({owner}) {village} se lagbhag {time} par uthayegi, {when}.",
        "pa": "SaathGaadi trip {trip} pakki: {reg} ({owner}) {village} ton lagbhag {time} te chukegi, {when}.",
    },
    "reassigned": {
        "en": "SaathGaadi: the driver for trip {trip} cancelled. We are arranging {reg} ({owner}). Same pickup and price.",
        "hi": "SaathGaadi: trip {trip} ka driver cancel. Hum {reg} ({owner}) laga rahe hain. Samay aur daam wahi.",
        "pa": "SaathGaadi: trip {trip} da driver cancel. Asin {reg} ({owner}) la rahe haan. Time te rate ohi.",
    },
    "offer": {
        "en": "SaathGaadi trip {trip}: {stops} to {mandi}, {when}. {out_kg} kg out, {back_kg} kg back. You earn {fare}. Reply YES {trip} or NO {trip}.",
        "hi": "SaathGaadi trip {trip}: {stops} se {mandi}, {when}. Jaate {out_kg} kg, aate {back_kg} kg. Kamai {fare}. Jawab YES {trip} ya NO {trip}.",
        "pa": "SaathGaadi trip {trip}: {stops} ton {mandi}, {when}. Jaande {out_kg} kg, aunde {back_kg} kg. Kamai {fare}. Jawab YES {trip} ja NO {trip}.",
    },
    "no_vehicle": {
        "en": "SaathGaadi: no pooled vehicle can take your load for {when} yet. Your request is saved, but no vehicle is booked. Try another time.",
        "hi": "SaathGaadi: {when} ke liye abhi koi saajha gaadi khaali nahi. Aapki maang save hai, par gaadi book nahi hui. Doosra samay try karein.",
        "pa": "SaathGaadi: {when} layi hale koi saanjhi gaddi khaali nahi. Tuhadi mang save hai, par gaddi book nahi hoi. Hor samaan try karo.",
    },
}


def render(kind: str, lang: str, **kw) -> str:
    t = TEMPLATES[kind].get(lang) or TEMPLATES[kind]["en"]
    return t.format(**kw)
