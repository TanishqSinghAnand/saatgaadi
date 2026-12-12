"""Collect every number the finale deck shows, straight from the backend, into deck_data.json.

Run with the service's Python:  ..\\..\\services\\saathgaadi-api\\.venv\\Scripts\\python.exe deck_data.py
"""
import csv
import json
import statistics as st
import sys
from pathlib import Path

API = Path(__file__).resolve().parents[2] / "services" / "saathgaadi-api"
sys.path.insert(0, str(API))

from saathgaadi.domain import District  # noqa: E402
from saathgaadi.evaluate import schedule, summarize  # noqa: E402
from saathgaadi.solvers import annealing, heuristic, ortools_solver, qubo  # noqa: E402
from saathgaadi.solvers.common import make_router  # noqa: E402

out = {}

# 1. the 30-district benchmark (bench/run_benchmark.py)
rows = list(csv.DictReader(open(API / "bench" / "results" / "benchmark.csv", encoding="utf-8")))
syn = [r for r in rows if r["district"].startswith("synthetic")]
bench = {}
for solver in ("heuristic", "ortools", "annealing", "qubo"):
    rs = [r for r in syn if r["solver"] == solver]
    f = lambda k: [float(r[k]) for r in rs]  # noqa: E731
    pct = lambda a, b: st.mean(100 * (1 - float(r[a]) / float(r[b])) for r in rs)  # noqa: E731
    bench[solver] = {
        "cost_cut": round(pct("cost_per_kg", "solo_cost_per_kg"), 1), "km_cut": round(pct("km", "solo_km"), 1),
        "fill": round(100 * st.mean(f("fill")), 1), "solo_fill": round(100 * st.mean(f("solo_fill")), 1),
        "late": int(sum(f("late_trips"))), "trips": int(sum(f("trips"))), "clashes": int(sum(f("vehicle_clashes"))),
        "solo_fallback": int(sum(f("unserved"))), "loads": int(sum(f("loads"))),
        "subsidy_pct": round(100 * sum(f("subsidy_rs")) / sum(f("paid_rs")), 1),
    }
out["bench"] = {"districts": len({r["district"] for r in syn}), "solvers": bench}

# 2. both demo districts with every solver (3 s each)
demo = {}
SOLVE = {"ortools": lambda d: ortools_solver.solve(d, 3), "annealing": lambda d: annealing.solve(d, 3),
         "qubo": lambda d: qubo.solve(d, 3), "heuristic": lambda d: heuristic.solve(d, deadhead=True)}
plans = {}
for key in ("kolar", "khanna"):
    demo[key] = {}
    for name, fn in SOLVE.items():
        d = District.demo(key)
        r = fn(d)
        s = summarize(d, r["trips"], r["unassigned_back"])
        p, b = s["pooled"], s["baseline"]
        demo[key][name] = {"trips": p["trips"], "solo_trips": b["trips"], "cost_per_kg": round(p["cost_per_kg"], 2),
                           "solo_cost_per_kg": round(b["cost_per_kg"], 2), "km": round(p["km"]), "solo_km": round(b["km"]),
                           "fill": round(100 * p["fill"]), "late": p["late_trips"], "loads": len(d.requests), "return_loads": len(d.backhauls),
                           "vehicles": len(d.vehicles)}
        if name == "ortools":
            plans[key] = (d, r)
out["demo"] = demo

# 3. a real OR-Tools trip for the pricing slide: the Khanna trip with the most shippers
def showcase(t):  # carries return loads, several shippers, and everyone saves a real amount
    worst = min(s["saves"] / s["solo"] for s in t.shares)
    return (bool(t.back), len(t.reqs) >= 3, round(worst, 2), len(t.reqs))


cands = [(key, t) for key, (d, r) in plans.items() for t in r["trips"]]
key, t = max(cands, key=lambda kt: showcase(kt[1]))
d = plans[key][0]
sc = schedule(d, t)
out["price_trip"] = {
    "district": d.name, "id": t.id, "window": t.window, "vehicle": t.vehicle.to_dict(), "stops": t.stops, "drops": t.drops,
    "km": round(t.out_km + t.ret_km), "fare": round(t.fare), "earn_back": round(t.earn_back), "earn_out": round(t.earn_out),
    "back_goods": sorted({b.goods for b in t.back}), "back_kg": t.back_load, "out_kg": t.out_load,
    "arrive": round(sc["arrive_mandi"]), "subsidy": round(t.subsidy),
    "shares": [{"shipper": s["shipper"], "goods": s["goods"], "kg": s["kg"], "km": round(s["km"]), "share": round(100 * s["share"]),
                "pays": round(s["pays"]), "solo": round(s["solo"]), "saves": round(s["saves"]), "capped": s["capped"]} for s in t.shares],
}

# 4. QUBO size and the energy check on the Kolar morning window
dk = District.demo("kolar")
w = "Tomorrow 5-7 AM"
loads = [x for x in dk.requests if x.window == w]
q, var, coef = qubo.build(dk, w, loads, dk.vehicles, make_router(dk))
nz = int(sum(1 for i in range(q.n) for j in range(i + 1, q.n) if q.Q[i, j] != 0))
out["qubo"] = {"loads": len(loads), "vehicles": len(dk.vehicles), "variables": q.n, "assignment": len(var),
               "slack": len(coef["slack"]), "quadratic_terms": nz}

# 5. tests and speech facts measured during the prototype round
out["tests"] = 69
out["speech"] = {"models": ["openai/whisper-large-v3-turbo", "vasista22/whisper-hindi-medium"], "seconds": 6.8, "audio_seconds": 6.0,
                 "languages": ["Hindi", "Punjabi", "Kannada", "English"]}

Path(__file__).with_name("deck_data.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
print(json.dumps({k: out[k] for k in ("bench", "qubo")}, indent=1))
print(json.dumps(out["demo"], indent=1))
print(json.dumps(out["price_trip"], indent=1, ensure_ascii=False)[:1500])
