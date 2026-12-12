"""Random but realistic districts for benchmarking: villages around one mandi, morning and late-morning
pickup windows, a mix of perishable and dry loads, return loads from input dealers, and a mixed fleet."""
from __future__ import annotations

import math
import random

from .domain import District, Load, Vehicle

W1, W2 = "Tomorrow 5-7 AM", "Tomorrow 9-11 AM"
GOODS = [("Tomato", True), ("Beans", True), ("Milk cans", True), ("Greens", True), ("Mango", True),
         ("Onion", False), ("Wheat", False), ("Potato", False), ("Groundnut", False), ("Maize", False)]
BACK_GOODS = ["Fertiliser", "Seed", "Cattle feed", "Groceries", "Crates and sacks", "Raw material"]
FLEET = [(750, "Mini truck"), (1000, "Pickup"), (1500, "Tempo"), (2000, "Mini truck")]


def make(seed: int, n_villages: int | None = None, n_loads: int | None = None) -> District:
    rng = random.Random(seed)
    nv = n_villages or rng.randint(12, 25)
    nl = n_loads or rng.randint(15, 40)
    mandi = "Mandi"
    villages: dict[str, tuple[float, float]] = {mandi: (0.0, 0.0)}
    for i in range(nv):
        r, a = rng.uniform(8, 35), rng.uniform(0, 2 * math.pi)
        villages[f"V{i + 1:02d}"] = (round(r * math.cos(a), 2), round(r * math.sin(a), 2))
    names = [v for v in villages if v != mandi]
    requests = []
    for i in range(nl):
        goods, perishable = rng.choice(GOODS)
        kg = rng.choice([150, 200, 250, 300, 350, 400, 500, 600, 700, 900])
        requests.append(Load(f"R{i + 1}", f"Farmer {i + 1}", goods, kg, rng.choice(names), mandi,
                             W1 if rng.random() < 0.7 else W2, perishable, "out"))
    backhauls = [Load(f"B{i + 1}", f"Dealer {i + 1}", rng.choice(BACK_GOODS), rng.choice([200, 250, 300, 400, 500, 600, 700]),
                      mandi, rng.choice(names), "Return leg", False, "back")
                 for i in range(int(nl * rng.uniform(0.4, 0.8)))]
    vehicles = []
    for i in range(max(4, nl // 3)):
        cap, typ = rng.choice(FLEET)
        vehicles.append(Vehicle(f"V{i + 1}", f"Owner {i + 1}", typ, f"PB-08 X {1000 + i}", cap, rng.choice(names)))
    return District(f"synthetic-{seed}", mandi, villages, {W1: (300, 420), W2: (540, 660)}, requests, backhauls, vehicles)
