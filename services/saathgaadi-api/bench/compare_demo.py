"""Print baseline vs heuristic vs OR-Tools on a demo district (default Khanna; pass e.g. "4 jalandhar"), trip by trip."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from saathgaadi.domain import District  # noqa: E402
from saathgaadi.evaluate import summarize  # noqa: E402
from saathgaadi.solvers import heuristic, ortools_solver  # noqa: E402

limit = float(sys.argv[1]) if len(sys.argv) > 1 else 4.0
key = sys.argv[2] if len(sys.argv) > 2 else "khanna"
for name, fn in [("heuristic", lambda d: heuristic.solve(d, deadhead=True)), ("ortools", lambda d: ortools_solver.solve(d, limit))]:
    d = District.demo(key)
    r = fn(d)
    s = summarize(d, r["trips"], r["unassigned_back"])
    p, b = s["pooled"], s["baseline"]
    served = sum(len(t.reqs) for t in r["trips"])
    print(f"{name:9s} trips {p['trips']:2d} vehicles {s['vehicles_used']:2d} | km {p['km']:7.1f} (solo {b['km']:7.1f}) | "
          f"Rs/kg {p['cost_per_kg']:.2f} (solo {b['cost_per_kg']:.2f}) | fill {p['fill'] * 100:4.1f}% (solo {b['fill'] * 100:4.1f}%) | "
          f"late trips {p['late_trips']} ({p['late_min']:.0f} min) | served {served}/{len(d.requests)} return {len(d.backhauls) - s['unassigned_back']}/{len(d.backhauls)} | {r['ms']:.0f} ms")
    for t in r["trips"]:
        print(f"    {t.id} {t.window[-8:]:>8} {t.vehicle.owner:10s} cap {t.vehicle.cap:4d} out {t.out_load:4d} back {t.back_load:4d} "
              f"fill {t.fill * 100:3.0f}%  {' > '.join(t.stops)}  |  {' > '.join(t.drops)}")
