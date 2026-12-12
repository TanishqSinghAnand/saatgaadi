"""Turn a booking transcript (Hindi, Punjabi, English or a mix, in native or Latin script) into booking slots.

The speech model gives us text; this module fills: goods, quantity (kg), pickup village, drop, day and pickup window.
Each slot carries a confidence so the read-back can ask again about anything we guessed.
"""
from __future__ import annotations

import difflib
import re
import unicodedata

from .domain import District

# ---- vocabulary (native script and common romanizations) ----
GOODS = {
    "Tomato": ["tomato", "tomatoes", "tamatar", "tamaatar", "tometo", "टमाटर", "ਟਮਾਟਰ"],
    "Onion": ["onion", "onions", "pyaz", "pyaaz", "piaz", "gandhe", "ganda", "प्याज", "प्याज़", "ਪਿਆਜ਼", "ਪਿਆਜ", "ਗੰਢੇ"],
    "Potato": ["potato", "potatoes", "aloo", "alu", "आलू", "ਆਲੂ"],
    "Milk cans": ["milk", "doodh", "dudh", "ਦੁੱਧ", "दूध"],
    "Mango": ["mango", "mangoes", "aam", "आम", "ਅੰਬ"],
    "Beans": ["beans", "phali", "बीन्स", "ਫਲੀਆਂ"],
    "Cabbage": ["cabbage", "patta gobi", "patta gobhi", "band gobi", "band gobhi", "पत्ता गोभी", "बंद गोभी", "ਬੰਦ ਗੋਭੀ"],
    "Cauliflower": ["cauliflower", "gobhi", "gobi", "phool gobhi", "phool gobi", "फूलगोभी", "गोभी", "ਗੋਭੀ", "ਫੁੱਲ ਗੋਭੀ"],
    "Wheat": ["wheat", "kanak", "gehun", "gehu", "gehoon", "ਕਣਕ", "गेहूं", "गेहूँ"],
    "Paddy": ["paddy", "rice", "jhona", "jhone", "dhan", "dhaan", "ਝੋਨਾ", "धान"],
    "Maize": ["maize", "corn", "makki", "makka", "ਮੱਕੀ", "मक्का"],
    "Mustard": ["mustard", "sarson", "sarhon", "ਸਰ੍ਹੋਂ", "ਸਰੋਂ", "सरसों"],
    "Kinnow": ["kinnow", "kinnu", "kinu", "ਕਿੰਨੂ", "किन्नू"],
    "Peas": ["peas", "peace", "pease", "matar", "mattar", "ਮਟਰ", "मटर"],
    "Carrot": ["carrot", "carrots", "gajar", "गाजर", "ਗਾਜਰ"],
    "Greens": ["greens", "palak", "saag", "पालक", "ਸਾਗ"],
    "Groundnut": ["groundnut", "peanut", "moongphali", "मूंगफली"],
}
PERISHABLE = {"Tomato", "Beans", "Milk cans", "Mango", "Greens", "Cabbage", "Carrot", "Cauliflower", "Peas", "Kinnow"}
UNITS = {  # word -> kg per unit
    "kg": 1, "kgs": 1, "kilo": 1, "kilos": 1, "kilogram": 1, "किलो": 1,
    "crate": 25, "crates": 25, "क्रेट": 25, "peti": 25, "पेटी": 25,
    "bag": 50, "bags": 50, "bori": 50, "बोरी": 50,
    "quintal": 100, "quintals": 100, "kwintal": 100, "क्विंटल": 100,
    "ton": 1000, "tonne": 1000, "टन": 1000, "ਟਨ": 1000,
    "ਕਿੱਲੋ": 1, "ਕਿਲੋ": 1, "ਕਰੇਟ": 25, "ਪੇਟੀ": 25, "ਬੋਰੀ": 50, "ਬੋਰੀਆਂ": 50, "boriyan": 50, "thaila": 50, "thaile": 50,
    "ਕੁਇੰਟਲ": 100, "kintal": 100, "mann": 40, "maund": 40, "ਮਣ": 40,
}
NUMBERS = {
    # Hindi
    "ek": 1, "do": 2, "teen": 3, "char": 4, "chaar": 4, "paanch": 5, "panch": 5, "chhe": 6, "saat": 7, "aath": 8, "nau": 9,
    "das": 10, "pandrah": 15, "bees": 20, "tees": 30, "chalees": 40, "pachaas": 50, "pachas": 50, "sau": 100,
    "एक": 1, "दो": 2, "तीन": 3, "चार": 4, "पांच": 5, "पाँच": 5, "छह": 6, "सात": 7, "आठ": 8, "नौ": 9,
    "दस": 10, "पंद्रह": 15, "बीस": 20, "तीस": 30, "चालीस": 40, "पचास": 50, "सौ": 100,
    # Punjabi
    "ikk": 1, "ik": 1, "tinn": 3, "panj": 5, "satt": 7, "atth": 8, "pandran": 15, "vih": 20, "veeh": 20, "tih": 30,
    "chali": 40, "panjah": 50, "ਇੱਕ": 1, "ਦੋ": 2, "ਤਿੰਨ": 3, "ਚਾਰ": 4, "ਪੰਜ": 5, "ਛੇ": 6, "ਸੱਤ": 7, "ਅੱਠ": 8, "ਨੌਂ": 9,
    "ਦਸ": 10, "ਪੰਦਰਾਂ": 15, "ਵੀਹ": 20, "ਤੀਹ": 30, "ਚਾਲੀ": 40, "ਪੰਜਾਹ": 50, "ਸੌ": 100,
    # English
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "fifteen": 15, "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "hundred": 100,
}
TOMORROW = {"kal", "kall", "kalh", "कल", "ਕੱਲ੍ਹ", "ਕੱਲ", "ਕਲ", "tomorrow"}
TODAY = {"aaj", "ajj", "आज", "ਅੱਜ", "today"}
EARLY = {"subah", "सुबह", "savere", "svere", "sawere", "tadke", "ਸਵੇਰੇ", "ਤੜਕੇ", "morning", "early"}
LATE_MORNING = {"dopahar", "dupehar", "दोपहर", "ਦੁਪਹਿਰ", "afternoon", "noon"}
MANDI_WORDS = {"mandi", "apmc", "market", "मंडी", "ਮੰਡੀ", "bazaar", "बाजार", "anaj"}
YES = {"haan", "ha", "haa", "haanji", "hanji", "aho", "हाँ", "हां", "ਹਾਂ", "ਹਾਂਜੀ", "ਆਹੋ", "ji", "yes", "ok", "okay", "theek", "ਠੀਕ"}
NO = {"nahi", "nahin", "नहीं", "ਨਹੀਂ", "no", "galat", "ਗਲਤ"}
# Gurmukhi (and common Latin) spellings of the demo districts' villages; the speech model may return either script
VILLAGE_ALIASES = {
    # Khanna
    "ਸਮਰਾਲਾ": "Samrala", "ਸਮਰਾਲੇ": "Samrala", "ਦੋਰਾਹਾ": "Doraha", "ਦੋਰਾਹੇ": "Doraha", "ਪਾਇਲ": "Payal", "ਅਮਲੋਹ": "Amloh",
    "ਸਰਹਿੰਦ": "Sirhind", "ਮਲੇਰਕੋਟਲਾ": "Malerkotla", "ਗੋਬਿੰਦਗੜ੍ਹ": "Mandi Gobindgarh", "gobindgarh": "Mandi Gobindgarh",
    "ਮਾਛੀਵਾੜਾ": "Machhiwara", "ਖਮਾਣੋਂ": "Khamanon", "ਬੀਜਾ": "Bija", "samrale": "Samrala", "dorahe": "Doraha",
    # Jalandhar
    "ਕਰਤਾਰਪੁਰ": "Kartarpur", "ਨਕੋਦਰ": "Nakodar", "ਫਿਲੌਰ": "Phillaur", "phillour": "Phillaur", "ਆਦਮਪੁਰ": "Adampur",
    "ਸ਼ਾਹਕੋਟ": "Shahkot", "ਨੂਰਮਹਿਲ": "Nurmahal", "ਗੁਰਾਇਆ": "Goraya", "guraya": "Goraya", "ਭੋਗਪੁਰ": "Bhogpur",
    "ਲੋਹੀਆਂ": "Lohian", "ਅਲਾਵਲਪੁਰ": "Alawalpur",
}
SUFFIXES = ("ke", "se", "ton", "nu", "ਤੋਂ", "ਨੂੰ")
TIME_WORDS = {"am", "pm", "baje", "vaje", "बजे", "ਵਜੇ", "o", "oclock"}
DIGITS = str.maketrans("०१२३४५६७८९੦੧੨੩੪੫੬੭੮੯", "01234567890123456789")  # Devanagari, Gurmukhi


def _known_words() -> set[str]:
    words = set(UNITS) | set(NUMBERS) | TOMORROW | TODAY | EARLY | LATE_MORNING | MANDI_WORDS | YES | NO | TIME_WORDS
    for ws in GOODS.values():
        words |= {w for w in ws if " " not in w}
    return words | {"from", "to", "the", "of", "and", "bhejna", "hai", "chahida", "bhejni", "bhejne"}


def _norm(text: str) -> str:
    t = unicodedata.normalize("NFC", text).translate(DIGITS).lower()
    t = re.sub(r"[,.!?;:\"“”'()\-]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def _tokens(t: str) -> list[str]:
    return t.split(" ")


def _strip_suffix(tok: str) -> str:
    for s in SUFFIXES:
        if tok.endswith(s) and len(tok) > len(s) + 2:
            return tok[: -len(s)]
    return tok


def language(t: str) -> str:
    if re.search(r"[\u0A00-\u0A7F]", t) or re.search(r"\b(savere|svere|kanak|jhona|aho|chahida|bhejni|gandhe|ajj|kall|haanji|vaje|pind)\b", t):
        return "pa"
    if re.search(r"[\u0900-\u097F]", t) or re.search(r"\b(kal|subah|bhejna|hai|se|chahiye|haan)\b", t):
        return "hi"
    return "en"


def _number_at(toks: list[str], i: int) -> tuple[int, int] | None:
    """(value, tokens used) for a number starting at toks[i]."""
    tok = toks[i]
    if re.fullmatch(r"\d+(\.\d+)?", tok):
        return int(float(tok)), 1
    m = re.fullmatch(r"(\d+)([a-zऀ-ॿ਀-੿]+)", tok)  # "20kg", "5quintal"
    if m:
        return int(m.group(1)), 1
    if tok in NUMBERS:
        n = NUMBERS[tok]
        # "bees paanch" (20 + 5)
        if i + 1 < len(toks) and toks[i + 1] in NUMBERS and NUMBERS[toks[i + 1]] < 10 <= n:
            return n + NUMBERS[toks[i + 1]], 2
        return n, 1
    return None


def _quantity(toks: list[str]) -> tuple[int | None, str | None, float]:
    for i in range(len(toks)):
        num = _number_at(toks, i)
        if num is None or (i + num[1] < len(toks) and toks[i + num[1]] in TIME_WORDS):
            continue
        n, used = num
        glued = re.fullmatch(r"\d+([a-zऀ-ॿ਀-੿]+)", toks[i])
        if glued and glued.group(1) in UNITS:
            return n * UNITS[glued.group(1)], f"{n} {glued.group(1)}", 0.95
        for j in range(i + used, min(i + used + 3, len(toks))):
            if _number_at(toks, j) is not None:
                break
            unit = toks[j] if toks[j] in UNITS else difflib.get_close_matches(toks[j], [u for u in UNITS if u.isascii()], 1, 0.8)
            if isinstance(unit, list):
                unit = unit[0] if unit else None
            if unit:
                return n * UNITS[unit], f"{n} {unit}", 0.95 if toks[j] in UNITS else 0.8
        if n >= 50:  # a bare big number is almost always kilograms
            return n, f"{n} kg", 0.6
    return None, None, 0.0


def _goods(t: str, toks: list[str], places: set[str] = frozenset()) -> tuple[str | None, float]:
    for name, words in GOODS.items():
        for w in words:
            if (" " in w and w in t) or w in toks or any(_strip_suffix(x) == w for x in toks):
                return name, 0.95
    latin = {w: name for name, ws in GOODS.items() for w in ws if w.isascii() and " " not in w}
    for tok in toks:
        m = difflib.get_close_matches(tok, list(latin), 1, 0.8)
        if m:
            return latin[m[0]], 0.75
    # a looser guess ("gubi" -> gobi) is marked unsure, so the read-back asks the farmer to confirm it
    for tok in toks:
        if len(tok) >= 4 and tok.isascii() and tok not in _KNOWN_WORDS and _strip_suffix(tok) not in places:
            m = difflib.get_close_matches(tok, list(latin), 1, 0.7)
            if m:
                return latin[m[0]], 0.5
    return None, 0.0


def _village(d: District, toks: list[str]) -> tuple[str | None, float]:
    names = {v.lower(): v for v in d.villages if v != d.mandi}
    joined = " ".join(toks)
    for low, v in names.items():  # multi-word names such as "Mandi Gobindgarh"
        if " " in low and low in joined:
            return v, 0.95
    cands = [(tok, _strip_suffix(tok)) for tok in toks]
    for tok, base in cands:  # exact, then known aliases
        for x in (tok, base):
            if x in names:
                return names[x], 0.95
            if x in VILLAGE_ALIASES and VILLAGE_ALIASES[x] in d.villages and VILLAGE_ALIASES[x] != d.mandi:
                return VILLAGE_ALIASES[x], 0.9
    # fuzzy: speech models misspell place names, or write them in Devanagari/Gurmukhi
    folded = {_fold(low.replace(" ", "")): v for low, v in names.items()}
    mandi_f = _fold(d.mandi.lower().split()[0])
    best, best_r = None, 0.0
    for tok, base in cands:
        if base in _KNOWN_WORDS or tok in _KNOWN_WORDS:
            continue
        form = _fold(base if base.isascii() else to_latin(base))
        if len(form) < 4 or form == mandi_f:
            continue
        for f, v in folded.items():
            r = difflib.SequenceMatcher(None, form, f).ratio()
            if r > best_r:
                best, best_r = v, r
    if best and best_r >= 0.75:
        return best, 0.75 if best_r < 0.9 else 0.85
    return None, 0.0


def _window(d: District, toks: list[str], t: str, perishable: bool) -> tuple[str, str, float]:
    day = "Tomorrow" if any(x in TOMORROW for x in toks) else "Today" if any(x in TODAY for x in toks) else "Tomorrow"
    day_conf = 0.95 if any(x in TOMORROW | TODAY for x in toks) else 0.5
    windows = sorted(d.windows.items(), key=lambda kv: kv[1][0])
    hour = re.search(r"\b(\d{1,2})\s*(am|baje|vaje|बजे|ਵਜੇ|o clock)\b", t)
    if hour:
        h = int(hour.group(1)) * 60
        best = min(windows, key=lambda kv: 0 if kv[1][0] <= h <= kv[1][1] else min(abs(h - kv[1][0]), abs(h - kv[1][1])))
        return day, best[0], min(day_conf, 0.9) if day_conf > 0.5 else 0.7
    if any(x in EARLY for x in toks):
        return day, windows[0][0], 0.9 if day_conf > 0.5 else 0.7
    if any(x in LATE_MORNING for x in toks):
        return day, windows[-1][0], 0.85 if day_conf > 0.5 else 0.7
    # nothing said about time: perishables go in the first window
    return day, (windows[0][0] if perishable else windows[-1][0]), 0.5


def parse(text: str, d: District) -> dict:
    t = _norm(text)
    toks = _tokens(t)
    kg, qty, qconf = _quantity(toks)
    goods, gconf = _goods(t, toks, {v.lower() for v in d.villages} | set(VILLAGE_ALIASES))
    village, vconf = _village(d, toks)
    perishable = goods in PERISHABLE
    day, window, wconf = _window(d, toks, t, perishable)
    slots = {
        "goods": {"value": goods, "conf": gconf},
        "kg": {"value": kg, "conf": qconf, "said": qty},
        "from": {"value": village, "conf": vconf},
        "to": {"value": d.mandi, "conf": 0.95 if any(x in MANDI_WORDS or _strip_suffix(x) in MANDI_WORDS for x in toks) else 0.7},
        "window": {"value": window, "conf": wconf, "day": day},
    }
    return finish(text, language(t), slots)


def finish(text: str, lang: str, slots: dict) -> dict:
    """The parse result for a set of slots: what is still missing, what is only a guess."""
    missing = [k for k, s in slots.items() if s["value"] in (None, "")]
    unsure = [k for k, s in slots.items() if s["value"] not in (None, "") and s["conf"] < 0.7]
    return {"text": text, "lang": lang, "slots": slots, "perishable": slots["goods"]["value"] in PERISHABLE,
            "missing": missing, "unsure": unsure, "complete": not missing}


def merge(prev: dict, new: dict, d: District) -> dict:
    """A follow-up answer ("4 quintal") added to what the caller said before ("cauliflower").
    A slot heard in this turn replaces the earlier one unless it is a weaker guess."""
    slots = {}
    for k, s in new["slots"].items():
        old = prev["slots"][k]
        heard = s["value"] not in (None, "") and (old["value"] in (None, "") or s["conf"] >= old["conf"])
        slots[k] = s if heard else old
    if slots["window"]["conf"] <= 0.5:  # no time said in any turn: the default window depends on the goods
        _, w, c = _window(d, [], "", slots["goods"]["value"] in PERISHABLE)
        slots["window"] = {**slots["window"], "value": w, "conf": c}
    lang = new["lang"] if new["lang"] != "en" else prev["lang"]  # a bare "4 quintal" says nothing about the language
    return finish(f"{prev['text']} · {new['text']}", lang, slots)


def intent(text: str) -> str | None:
    """Yes/no reply to a read-back."""
    toks = set(_tokens(_norm(text)))
    if toks & NO:
        return "no"
    if toks & YES:
        return "yes"
    return None


ASK = {
    "hi": {"goods": "Kaunsa maal bhejna hai?", "kg": "Kitne kilo ya kitne crate?", "from": "Kis gaon se uthana hai?", "window": "Kab uthana hai?"},
    "pa": {"goods": "Ki bhejna hai?", "kg": "Kinne quintal ja kinniyan boriyan?", "from": "Kehde pind ton chukna hai?", "window": "Kadon chukna hai?"},
    "en": {"goods": "What are you sending?", "kg": "How many kg or crates?", "from": "Which village is the pickup?", "window": "When should we pick up?"},
}


def readback(p: dict) -> str:
    """What the system says back. Asks for missing slots first; otherwise reads the booking for a yes."""
    lang, s = p["lang"], p["slots"]
    if p["missing"]:
        return ASK[lang][p["missing"][0]]
    qty = s["kg"]["said"] or f"{s['kg']['value']} kg"
    goods, village, mandi = s["goods"]["value"], s["from"]["value"], s["to"]["value"]
    when = s["window"]["value"].replace("Tomorrow ", "").replace("Today ", "")
    day = s["window"]["day"]
    if lang == "pa":
        dpa = "kall" if day == "Tomorrow" else "ajj"
        return f"{qty} {goods}, {village} ton {mandi}, {dpa} {when}. Theek aa? 'Haanji' bolo."
    if lang == "hi":
        dhi = "kal" if day == "Tomorrow" else "aaj"
        return f"{qty} {goods}, {village} se {mandi}, {dhi} {when}. Sahi hai? 'Haan' boliye."
    return f"{qty} of {goods} from {village} to {mandi}, {day.lower()} {when}. Is that right? Say yes."


# ---- Indic script -> Latin, for matching place names the speech model writes in Devanagari/Gurmukhi ----
# Gurmukhi shares Devanagari's (ISCII) layout, so we shift it into Devanagari first.
_BLOCKS = {0x0A00: 0x0900}  # Gurmukhi
_V = {"अ": "a", "आ": "a", "इ": "i", "ई": "i", "उ": "u", "ऊ": "u", "ए": "e", "ऐ": "ai", "ओ": "o", "औ": "au", "ऋ": "ri",
      "ऎ": "e", "ऒ": "o"}
_C = {"क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "n", "च": "ch", "छ": "chh", "ज": "j", "झ": "jh", "ञ": "n",
      "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n", "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n",
      "प": "p", "फ": "ph", "ब": "b", "भ": "bh", "म": "m", "य": "y", "र": "r", "ल": "l", "ळ": "l", "व": "v",
      "श": "sh", "ष": "sh", "स": "s", "ह": "h", "ड़": "r", "ढ़": "rh", "ज़": "z", "फ़": "f"}
_M = {"ा": "a", "ि": "i", "ी": "i", "ु": "u", "ू": "u", "े": "e", "ै": "ai", "ो": "o", "ौ": "au", "ृ": "ri",
      "ॆ": "e", "ॊ": "o"}
_NASAL = {"ं", "ँ", "॰"}  # anusvara, chandrabindu, Gurmukhi tippi (shifted)


_GURMUKHI_FIX = {"ੰ": "ਂ", "ੱ": ""}  # tippi -> bindi (nasal); addak (doubling mark) dropped


def _to_deva(s: str) -> str:
    out = []
    for ch in s:
        ch = _GURMUKHI_FIX.get(ch, ch)
        if not ch:
            continue
        o = ord(ch)
        for base, deva in _BLOCKS.items():
            if base <= o < base + 0x80:
                ch = chr(o - base + deva)
                break
        out.append(ch)
    return unicodedata.normalize("NFC", "".join(out))


_KNOWN_WORDS: set[str] = set()


def to_latin(word: str) -> str:
    """Rough phonetic Latin form: 'समराला' / 'ਸਮਰਾਲਾ' -> 'samrala'. Good enough for fuzzy matching, not for display."""
    s = _to_deva(word)
    out, i = [], 0
    while i < len(s):
        ch = s[i]
        nxt = s[i + 1] if i + 1 < len(s) else ""
        if nxt == "़":  # nukta
            ch, i = ch + nxt, i + 1
            nxt = s[i + 1] if i + 1 < len(s) else ""
        if ch in _C:
            out.append(_C[ch])
            if nxt == "्":
                i += 1
            elif nxt in _M:
                out.append(_M[nxt])
                i += 1
            else:
                out.append("ə")  # inherent vowel; Hindi/Punjabi drop some of these (below)
        elif ch in _V:
            out.append(_V[ch])
        elif ch in _NASAL:
            out.append("n")
        elif ch.isascii():
            out.append(ch)
        i += 1
    lat = "".join(out)
    # schwa deletion: drop the final inherent vowel, and a medial one between VC_CV (samərala -> samrala)
    if lat.endswith("ə") and len(lat) > 2:
        lat = lat[:-1]
    lat = re.sub(r"(?<=[aeiouə][bcdfghjklmnpqrstvyz])ə(?=[bcdfghjklmnpqrstvyz]+[aeiou])", "", lat)
    lat = lat.replace("ə", "a")
    return lat


def _fold(s: str) -> str:
    """Spelling-insensitive form for comparison: lower-case, single vowels, w=v."""
    s = s.lower().replace("w", "v")
    return re.sub(r"([aeiou])\1+", r"\1", s)


def native_names(d: District, script: str) -> list[str]:
    """Village names to put in the speech model's vocabulary hint, in the given script ('latin', 'deva', 'guru')."""
    out = []
    for v in d.villages:
        if script == "latin":
            out.append(v)
            continue
        for alias, target in VILLAGE_ALIASES.items():
            if target != v or alias.isascii():
                continue
            if script == "guru" and re.search(r"[਀-੿]", alias):
                out.append(alias)
            elif script == "deva" and re.search(r"[਀-੿]", alias):
                out.append(_to_deva(alias))  # Gurmukhi names shift cleanly into Devanagari
            else:
                continue
            break
    return out


_KNOWN_WORDS = _known_words()
