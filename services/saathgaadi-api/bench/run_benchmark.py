"""Benchmark: solo trips (today) vs four pooling solvers across many random districts:
the app's sweep heuristic, OR-Tools, classical simulated annealing, and the quantum-inspired QUBO annealer.

Usage: python bench/run_benchmark.py [n_districts] [seconds_per_solve]
Writes bench/results/benchmark.csv and bench/results/benchmark.md
"""
import csv
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from saathgaadi import synth  # noqa: E402
from saathgaadi.domain import District  # noqa: E402
from saathgaadi.evaluate import summarize  # noqa: E402
from saathgaadi.solvers import annealing, heuristic, ortools_solver, qubo  # noqa: E402

N = int(sys.argv[1]) if len(sys.argv) > 1 else 30
LIMIT = float(sys.argv[2]) if len(sys.argv) > 2 else 3.0
SOLVERS = {"heuristic": lambda d: heuristic.solve(d, deadhead=True), "ortools": lambda d: ortools_solver.solve(d, LIMIT),
           "annealing": lambda d: annealing.solve(d, LIMIT), "qubo": lambda d: qubo.solve(d, LIMIT)}
NAMES = {"heuristic": "Sweep heuristic", "ortools": "OR-Tools", "annealing": "Simulated annealing", "qubo": "QUBO annealing"}

rows = []
districts = [(f"{k}-demo", (lambda k=k: District.demo(k))) for k in ("khanna", "jalandhar")] + [(f"synthetic-{s}", (lambda s=s: synth.make(s))) for s in range(1, N + 1)]
for name, make in districts:
    for solver, fn in SOLVERS.items():
        d = make()
        r = fn(d)
        s = summarize(d, r["trips"], r["unassigned_back"])
        p, b = s["pooled"], s["baseline"]
        row = {
            "district": name, "solver": solver, "loads": len(d.requests), "return_loads": len(d.backhauls), "vehicles": len(d.vehicles),
            "trips": p["trips"], "solo_trips": b["trips"], "km": round(p["km"], 1), "solo_km": round(b["km"], 1),
            "cost_per_kg": round(p["cost_per_kg"], 3), "solo_cost_per_kg": round(b["cost_per_kg"], 3),
            "fill": round(p["fill"], 3), "solo_fill": round(b["fill"], 3),
            "late_trips": p["late_trips"], "late_min": round(p["late_min"], 1), "vehicle_clashes": p["vehicle_clashes"], "subsidy_rs": round(p["platform_subsidy"]), "paid_rs": round(p["paid"]),
            "unserved": len(s["unserved"]), "return_carried": len(d.backhauls) - s["unassigned_back"], "ms": round(r["ms"], 1),
        }
        rows.append(row)
        print(f"{name:14s} {solver:9s} trips {row['trips']:3d}/{row['solo_trips']:3d}  cost/kg {row['cost_per_kg']:.2f}/{row['solo_cost_per_kg']:.2f}"
              f"  fill {row['fill']:.2f}  late {row['late_trips']}  clashes {row['vehicle_clashes']}  unserved {row['unserved']}  {row['ms']:.0f} ms", flush=True)

out = ROOT / "bench" / "results"
out.mkdir(parents=True, exist_ok=True)
with open(out / "benchmark.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)


def agg(solver: str) -> dict:
    rs = [r for r in rows if r["solver"] == solver and r["district"].startswith("synthetic")]
    pct = lambda a, b: [100 * (1 - r[a] / r[b]) for r in rs if r[b]]  # noqa: E731
    return {
        "cost": pct("cost_per_kg", "solo_cost_per_kg"), "km": pct("km", "solo_km"), "trips": pct("trips", "solo_trips"),
        "fill": [100 * r["fill"] for r in rs], "solo_fill": [100 * r["solo_fill"] for r in rs],
        "late": sum(r["late_trips"] for r in rs), "trips_total": sum(r["trips"] for r in rs),
        "clash": sum(r["vehicle_clashes"] for r in rs),
        "subsidy": sum(r["subsidy_rs"] for r in rs), "paid": sum(r["paid_rs"] for r in rs),
        "unserved": sum(r["unserved"] for r in rs), "loads": sum(r["loads"] for r in rs),
        "ret": sum(r["return_carried"] for r in rs), "ret_total": sum(r["return_loads"] for r in rs),
        "ms": [r["ms"] for r in rs],
    }


def ms(xs):
    return f"{st.mean(xs):.1f} ± {st.pstdev(xs):.1f}"


A = {s: agg(s) for s in SOLVERS}
cols = list(SOLVERS)


def row(label, fn):
    return f"| {label} | " + " | ".join(fn(A[c]) for c in cols) + " |"


lines = [f"# Pooling benchmark: {N} random districts (+ Khanna and Jalandhar demos), {LIMIT:g} s per solve", "",
         "Baseline: every load hires the smallest vehicle that fits and drives back empty.",
         "Pooled km include the drive from each owner's home village. Loads no pooled vehicle can take fall back to a solo trip "
         "at solo cost. Late = a pickup outside its window, or arrival at the mandi more than 60 min after the window closes.", "",
         "| Metric (mean ± sd across districts) | " + " | ".join(NAMES[c] for c in cols) + " |",
         "|---|" + "---|" * len(cols)]
lines += [
    row("Cost per kg vs solo trips (% lower)", lambda a: ms(a["cost"])),
    row("Vehicle km vs solo trips (% lower)", lambda a: ms(a["km"])),
    row("Trips vs solo trips (% fewer)", lambda a: ms(a["trips"])),
    row(f"Fill rate, out + back (%) (solo: {st.mean(A['ortools']['solo_fill']):.1f})", lambda a: ms(a["fill"])),
    row("Late trips", lambda a: f"{a['late']} of {a['trips_total']}"),
    row("Same vehicle booked twice in one window", lambda a: str(a["clash"])),
    row("Loads to mandi sent solo (no pooled vehicle free)", lambda a: f"{a['unserved']} of {a['loads']}"),
    row("Return loads carried", lambda a: f"{a['ret']} of {a['ret_total']}"),
    row("Platform subsidy (share of what shippers pay)", lambda a: f"{100 * a['subsidy'] / a['paid']:.2f}%"),
    row("Solve time (ms)", lambda a: ms(a["ms"])),
]
(out / "benchmark.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("\n".join(lines))
