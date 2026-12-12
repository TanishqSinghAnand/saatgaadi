"""Build the Jalandhar (Punjab, Doaba potato and vegetable belt) demo district from approximate village coordinates.

    python scripts/make_jalandhar_demo.py
"""
import json
import math
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "saathgaadi" / "data" / "jalandhar_demo.json"
MANDI = "Jalandhar Mandi"
CENTER = (31.326, 75.576)  # Jalandhar
PLACES = {  # approximate lat, lon
    MANDI: CENTER, "Kartarpur": (31.441, 75.498), "Nakodar": (31.126, 75.476), "Phillaur": (31.019, 75.790),
    "Adampur": (31.432, 75.715), "Shahkot": (31.081, 75.338), "Nurmahal": (31.093, 75.596), "Goraya": (31.125, 75.772),
    "Bhogpur": (31.554, 75.645), "Lohian": (31.162, 75.205), "Alawalpur": (31.431, 75.656),
}
KM_LAT, KM_LON = 111.0, 111.0 * math.cos(math.radians(CENTER[0]))
villages = {k: [round((lon - CENTER[1]) * KM_LON, 1), round((lat - CENTER[0]) * KM_LAT, 1)] for k, (lat, lon) in PLACES.items()}
W1, W2 = "Tomorrow 5-7 AM", "Tomorrow 9-11 AM"

R = [  # shipper, goods, kg, village, window, perishable
    ("Kulwant Singh", "Potato", 1200, "Kartarpur", W1, False), ("Paramjit Kaur", "Cauliflower", 400, "Kartarpur", W1, True),
    ("Sarbjit Singh", "Potato", 1500, "Nakodar", W1, False), ("Rajwinder Kaur", "Peas", 300, "Nakodar", W1, True),
    ("Jasbir Singh", "Carrot", 500, "Phillaur", W1, True), ("Harbhajan Singh", "Milk cans", 300, "Goraya", W1, True),
    ("Mandeep Kaur", "Cabbage", 450, "Nurmahal", W1, True), ("Tarsem Lal", "Potato", 900, "Adampur", W1, False),
    ("Sukhjinder Singh", "Tomato", 350, "Alawalpur", W1, True), ("Gurnam Singh", "Cauliflower", 300, "Bhogpur", W1, True),
    ("Avtar Singh", "Potato", 1100, "Shahkot", W1, False), ("Kamaljit Kaur", "Peas", 250, "Lohian", W1, True),
    ("Balbir Singh", "Maize", 1000, "Shahkot", W2, False), ("Charanjit Singh", "Wheat", 1200, "Phillaur", W2, False),
    ("Jaswant Kaur", "Potato", 800, "Bhogpur", W2, False), ("Ram Lubhaya", "Mustard", 400, "Nakodar", W2, False),
]
B = [  # dealer, goods, kg, village
    ("Doaba Khad Store", "DAP fertiliser", 700, "Kartarpur"), ("Nakodar Agro Inputs", "Urea", 600, "Nakodar"),
    ("Doaba Seed Potato Depot", "Seed potato", 800, "Adampur"), ("Verka Feed Depot", "Cattle feed", 400, "Goraya"),
    ("Phillaur Traders", "Groceries", 300, "Phillaur"), ("Shahkot Khad Bhandar", "Urea", 500, "Shahkot"),
    ("Bhogpur Agri", "Crates and sacks", 250, "Bhogpur"), ("Nurmahal Kisan Store", "Wheat seed", 450, "Nurmahal"),
]
V = [  # owner, type, reg, kg, base
    ("Harjit Singh", "Mini truck", "PB-08 C 2214", 3000, "Kartarpur"), ("Joginder Singh", "Mini truck", "PB-08 C 5530", 3000, "Nakodar"),
    ("Satpal Singh", "Tempo", "PB-08 B 7712", 2000, "Phillaur"), ("Mohan Lal", "Pickup", "PB-08 P 3381", 1500, "Adampur"),
    ("Nirmal Singh", "Tempo", "PB-08 B 4420", 2000, "Shahkot"), ("Sohan Singh", "Mini truck", "PB-08 C 9015", 3000, "Bhogpur"),
    ("Ajit Singh", "Pickup", "PB-08 P 6602", 1500, "Nurmahal"), ("Rakesh Kumar", "Tempo", "PB-08 B 1187", 2000, "Goraya"),
    ("Pritam Singh", "Pickup", "PB-08 P 8840", 1500, "Lohian"), ("Gian Chand", "Mini truck", "PB-08 C 3376", 3000, "Alawalpur"),
]
data = {
    "name": "Jalandhar, Punjab (demo)", "mandi": MANDI, "home": "Kartarpur", "villages": villages,
    "windows": {W1: [300, 420], W2: [540, 660]},
    "samples": [
        "Kall savere 15 bori aloo Kartarpur ton Jalandhar mandi bhejne ne",
        "ਕੱਲ੍ਹ ਸਵੇਰੇ ਦਸ ਕੁਇੰਟਲ ਆਲੂ ਨਕੋਦਰ ਤੋਂ ਮੰਡੀ ਭੇਜਣੇ ਹਨ",
        "Kal subah 6 quintal gobhi Phillaur se Jalandhar mandi bhejna hai",
        "Tomorrow morning 20 crates carrots from Adampur to Jalandhar mandi",
        "Kall savere 8 quintal matar Nurmahal ton Jalandhar mandi bhejni hai",
    ],
    "requests": [{"id": f"R{i + 1}", "shipper": s, "goods": g, "kg": kg, "from": v, "to": MANDI, "window": w, "perishable": p, "type": "out"}
                 for i, (s, g, kg, v, w, p) in enumerate(R)],
    "backhauls": [{"id": f"B{i + 1}", "shipper": s, "goods": g, "kg": kg, "from": MANDI, "to": v, "window": "Return leg", "perishable": False, "type": "back"}
                  for i, (s, g, kg, v) in enumerate(B)],
    "vehicles": [{"id": f"V{i + 1}", "owner": o, "type": t, "reg": r, "cap": c, "base": b} for i, (o, t, r, c, b) in enumerate(V)],
}
OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
print("wrote", OUT, {k: v for k, v in villages.items()})
