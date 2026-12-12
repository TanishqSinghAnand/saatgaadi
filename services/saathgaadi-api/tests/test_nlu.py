import pytest

from saathgaadi.domain import District
from saathgaadi.nlu import intent, parse, readback

D = District.demo("jalandhar")
W1, W2 = "Tomorrow 5-7 AM", "Tomorrow 9-11 AM"


def slots(text):
    p = parse(text, D)
    s = p["slots"]
    return p, s["goods"]["value"], s["kg"]["value"], s["from"]["value"], s["window"]["value"]


# ---- Jalandhar district ----
@pytest.mark.parametrize("text, goods, kg, village, window, lang", [
    ("Kal subah 8 quintal pyaz Kartarpur se Jalandhar mandi bhejna hai", "Onion", 800, "Kartarpur", W1, "hi"),
    ("Tomorrow morning 30 bag potato from Adampur to Jalandhar mandi", "Potato", 1500, "Adampur", W1, "en"),
    # Gurmukhi script, with a Punjabi number word and Gurmukhi place name
    ("ਕੱਲ੍ਹ ਸਵੇਰੇ ਦਸ ਕੁਇੰਟਲ ਆਲੂ ਨਕੋਦਰ ਤੋਂ ਮੰਡੀ ਭੇਜਣੇ ਹਨ", "Potato", 1000, "Nakodar", W1, "pa"),
    # Devanagari
    ("कल सुबह 5 क्विंटल आलू Phillaur से मंडी भेजना है", "Potato", 500, "Phillaur", W1, "hi"),
    # misspelled village from the speech model, compound number "bees paanch" = 25
    ("kal bees paanch crate gajar nakodur se", "Carrot", 625, "Nakodar", W1, "hi"),
    # a time is not a quantity
    ("Kal subah 7 baje 8 quintal pyaz Shahkot se mandi", "Onion", 800, "Shahkot", W1, "hi"),
    ("tomorrow 10 am 400 kg groundnut from Lohian", "Groundnut", 400, "Lohian", W2, "en"),
])
def test_parse(text, goods, kg, village, window, lang):
    p, g, k, v, w = slots(text)
    assert (g, k, v, w, p["lang"]) == (goods, kg, village, window, lang)
    assert p["complete"]


def test_missing_slot_asks_in_same_language():
    p = parse("kal 20 crate tamatar bhejna hai", D)
    assert p["missing"] == ["from"]
    assert readback(p) == "Kis gaon se uthana hai?"


def test_bare_number_is_kg_but_unsure():
    p = parse("tomorrow 300 onion from Kartarpur", D)
    assert p["slots"]["kg"]["value"] == 300 and "kg" in p["unsure"]


def test_readback_hindi():
    p = parse("Kal subah 8 quintal pyaz Kartarpur se Jalandhar mandi bhejna hai", D)
    assert readback(p) == "8 quintal Onion, Kartarpur se Jalandhar Mandi, kal 5-7 AM. Sahi hai? 'Haan' boliye."


def test_jalandhar_village_in_gurmukhi():
    assert parse("ਕੱਲ੍ਹ 10 ਕੁਇੰਟਲ ਗਾਜਰ ਫਿਲੌਰ ਤੋਂ", D)["slots"]["from"]["value"] == "Phillaur"


@pytest.mark.parametrize("text, want", [("haan", "yes"), ("ਹਾਂਜੀ", "yes"), ("haan ji", "yes"), ("nahi", "no"),
                                         ("नहीं", "no"), ("ok", "yes"), ("hmm", None)])
def test_intent(text, want):
    assert intent(text) == want


# ---- Khanna district ----
K = District.demo("khanna")


@pytest.mark.parametrize("text, goods, kg, village, lang", [
    ("Kall savere 20 quintal jhona Samrala ton Khanna mandi bhejna hai", "Paddy", 2000, "Samrala", "pa"),
    ("ਕੱਲ੍ਹ ਸਵੇਰੇ ਵੀਹ ਬੋਰੀਆਂ ਆਲੂ ਦੋਰਾਹਾ ਤੋਂ ਮੰਡੀ ਭੇਜਣੇ ਹਨ", "Potato", 1000, "Doraha", "pa"),
    ("Kal subah 4 quintal gobhi Payal se Khanna mandi bhejna hai", "Cauliflower", 400, "Payal", "hi"),
    ("Tomorrow morning 12 crates peas from Sirhind to Khanna", "Peas", 300, "Sirhind", "en"),
    ("kall 25 mann kanak mandi gobindgarh ton", "Wheat", 1000, "Mandi Gobindgarh", "pa"),
    ("ਕੱਲ੍ਹ ੧੫ ਕੁਇੰਟਲ ਕਣਕ ਸਮਰਾਲੇ ਤੋਂ", "Wheat", 1500, "Samrala", "pa"),
    ("kal 10 quintal band gobhi machiwara se", "Cabbage", 1000, "Machhiwara", "hi"),
])
def test_parse_punjabi(text, goods, kg, village, lang):
    p = parse(text, K)
    s = p["slots"]
    assert (s["goods"]["value"], s["kg"]["value"], s["from"]["value"], p["lang"]) == (goods, kg, village, lang)


def test_punjabi_readback_and_yes():
    p = parse("Kall savere 20 quintal jhona Samrala ton Khanna mandi bhejna hai", K)
    assert readback(p) == "20 quintal Paddy, Samrala ton Khanna Grain Market, kall 5-7 AM. Theek aa? 'Haanji' bolo."
    assert intent("aho ji") == "yes" and intent("ਹਾਂਜੀ") == "yes" and intent("ਨਹੀਂ") == "no"


def test_punjabi_asks_for_missing_village():
    p = parse("kall savere 20 quintal jhona", K)
    assert p["missing"] == ["from"] and readback(p) == "Kehde pind ton chukna hai?"


@pytest.mark.parametrize("text, village", [
    ("कल सुबह 5 क्विंटल आलू समराला से मंडी", "Samrala"),     # Devanagari place name
    ("ਕੱਲ੍ਹ 10 ਕੁਇੰਟਲ ਕਣਕ ਮਲੇਰਕੋਟਲਾ ਤੋਂ", "Malerkotla"),   # Gurmukhi, not in the alias list
    ("kal 8 quintal aloo machiwada se", "Machhiwara"),        # misspelt by the speech model
    ("tomorrow 12 crates peas from sirhindh", "Sirhind"),
])
def test_village_from_any_script_or_spelling(text, village):
    assert parse(text, K)["slots"]["from"]["value"] == village


def test_known_words_are_not_villages():
    p = parse("kall savere 20 quintal jhona", K)
    assert p["slots"]["from"]["value"] is None
