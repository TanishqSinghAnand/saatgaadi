"""Build the Khanna (Punjab) demo district from approximate village coordinates.

    python scripts/make_khanna_demo.py
"""
import json
import math
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "saathgaadi" / "data" / "khanna_demo.json"
MANDI = "Khanna Grain Market"
CENTER = (30.705, 76.222)  # Khanna
PLACES = {  # approximate lat, lon
    MANDI: CENTER, "Samrala": (30.836, 76.190), "Doraha": (30.799, 76.021), "Payal": (30.722, 76.068),
    "Amloh": (30.607, 76.233), "Sirhind": (30.643, 76.381), "Malerkotla": (30.531, 75.879),
    "Mandi Gobindgarh": (30.668, 76.300), "Machhiwara": (30.918, 76.197), "Khamanon": (30.817, 76.355), "Bija": (30.756, 76.175),
}
KM_LAT, KM_LON = 111.0, 111.0 * math.cos(math.radians(CENTER[0]))
villages = {k: [round((lon - CENTER[1]) * KM_LON, 1), round((lat - CENTER[0]) * KM_LAT, 1)] for k, (lat, lon) in PLACES.items()}
W1, W2 = "Tomorrow 5-7 AM", "Tomorrow 9-11 AM"

R = [  # shipper, goods, kg, village, window, perishable
    ("Gurpreet Singh", "Paddy", 1500, "Samrala", W1, False), ("Harjinder Kaur", "Potato", 600, "Samrala", W1, False),
    ("Balwinder Singh", "Paddy", 1200, "Doraha", W1, False), ("Sukhdev Singh", "Cauliflower", 400, "Payal", W1, True),
    ("Manjit Kaur", "Milk cans", 300, "Bija", W1, True), ("Jaspal Singh", "Peas", 350, "Amloh", W1, True),
    ("Kuldeep Singh", "Potato", 800, "Sirhind", W1, False), ("Amrik Singh", "Paddy", 1800, "Malerkotla", W1, False),
    ("Ravinder Kaur", "Kinnow", 500, "Mandi Gobindgarh", W1, True), ("Satnam Singh", "Cauliflower", 300, "Machhiwara", W1, True),
    ("Paramjit Singh", "Paddy", 1400, "Khamanon", W1, False), ("Navdeep Kaur", "Peas", 250, "Doraha", W1, True),
    ("Lakhwinder Singh", "Maize", 900, "Payal", W2, False), ("Gurmeet Kaur", "Potato", 700, "Machhiwara", W2, False),
    ("Hardeep Singh", "Mustard", 500, "Amloh", W2, False), ("Baljit Singh", "Paddy", 1100, "Sirhind", W2, False),
]
B = [  # dealer, goods, kg, village
    ("Khanna Khad Bhandar", "DAP fertiliser", 800, "Samrala"), ("Punjab Agro Inputs", "Urea", 600, "Doraha"),
    ("Kisan Seed Store", "Wheat seed", 500, "Malerkotla"), ("Verka Feed Depot", "Cattle feed", 400, "Bija"),
    ("Sirhind Agro", "Wheat seed", 450, "Sirhind"), ("Gobindgarh Traders", "Groceries", 300, "Mandi Gobindgarh"),
    ("Amloh Khad Store", "Urea", 500, "Amloh"), ("Machhiwara Agri", "DAP fertiliser", 700, "Machhiwara"),
]
V = [  # owner, type, reg, kg, base
    ("Gurdev Singh", "Mini truck", "PB-10 C 4412", 3000, "Samrala"), ("Jagtar Singh", "Mini truck", "PB-26 C 1180", 3000, "Payal"),
    ("Sukhwinder Singh", "Tempo", "PB-10 C 2231", 2000, "Doraha"), ("Rajinder Singh", "Pickup", "PB-23 P 7710", 1500, "Sirhind"),
    ("Mohinder Singh", "Mini truck", "PB-28 C 3309", 3000, "Malerkotla"), ("Iqbal Khan", "Tempo", "PB-28 C 5521", 2000, "Malerkotla"),
    ("Harpal Singh", "Pickup", "PB-10 P 6644", 1500, "Machhiwara"), ("Bhupinder Singh", "Mini truck", "PB-23 M 9081", 1000, "Amloh"),
    ("Darshan Singh", "Tempo", "PB-26 C 4470", 2000, "Khamanon"), ("Kewal Krishan", "Pickup", "PB-23 P 1290", 1500, "Mandi Gobindgarh"),
]
data = {
    "name": "Khanna, Punjab (demo)", "mandi": MANDI, "home": "Samrala", "villages": villages,
    "windows": {W1: [300, 420], W2: [540, 660]},
    "samples": [
        "Kall savere 12 bori aloo Doraha ton Khanna mandi bhejne ne",
        "ਕੱਲ੍ਹ ਸਵੇਰੇ ਵੀਹ ਬੋਰੀਆਂ ਆਲੂ ਦੋਰਾਹਾ ਤੋਂ ਮੰਡੀ ਭੇਜਣੇ ਹਨ",
        "Kal subah 4 quintal gobhi Payal se Khanna mandi bhejna hai",
        "Tomorrow morning 12 crates peas from Sirhind to Khanna",
        "Kall savere 20 quintal jhona Samrala ton Khanna mandi bhejna hai",
    ],
    "requests": [{"id": f"R{i + 1}", "shipper": s, "goods": g, "kg": kg, "from": v, "to": MANDI, "window": w, "perishable": p, "type": "out"}
                 for i, (s, g, kg, v, w, p) in enumerate(R)],
    "backhauls": [{"id": f"B{i + 1}", "shipper": s, "goods": g, "kg": kg, "from": MANDI, "to": v, "window": "Return leg", "perishable": False, "type": "back"}
                  for i, (s, g, kg, v) in enumerate(B)],
    "vehicles": [{"id": f"V{i + 1}", "owner": o, "type": t, "reg": r, "cap": c, "base": b} for i, (o, t, r, c, b) in enumerate(V)],
}
OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
print("wrote", OUT, {k: v for k, v in villages.items()})
