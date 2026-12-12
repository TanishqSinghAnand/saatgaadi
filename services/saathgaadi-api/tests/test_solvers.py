import pytest

from saathgaadi import synth
from saathgaadi.domain import District
from saathgaadi.evaluate import summarize
from saathgaadi.solvers import heuristic, ortools_solver


def test_heuristic_matches_mobile_app_engine():
    """Same numbers the app's engine.js shows (no deadhead, as the app computes it)."""
    d = District.demo()
    r = heuristic.solve(d)
    s = summarize(d, r["trips"], r["unassigned_back"])
    assert s["pooled"]["trips"] == 6
    assert round(s["pooled"]["fill"], 4) == 0.5451
    assert round(s["pooled"]["km"], 1) == 487.9


@pytest.mark.parametrize("key", ["jalandhar", "khanna"])
def test_ortools_demo_is_feasible_and_cheaper_than_solo(key):
    d = District.demo(key)
    r = ortools_solver.solve(d, 2)
    s = summarize(d, r["trips"], r["unassigned_back"])
    p = s["pooled"]
    assert s["unserved"] == [] and p["late_trips"] == 0 and p["vehicle_clashes"] == 0
    assert p["cost_per_kg"] < 0.6 * s["baseline"]["cost_per_kg"]
    for t in r["trips"]:
        assert t.out_load <= t.vehicle.cap and t.back_load <= t.vehicle.cap
        # shippers' shares plus any platform subsidy (price cap) cover the whole outbound fare
        assert abs(sum(x["share"] for x in t.shares) + t.subsidy / t.earn_out - 1) < 1e-6


def test_every_shipper_pays_less_than_solo():
    d = District.demo()
    for t in ortools_solver.solve(d, 2)["trips"]:
        for s in t.shares + t.back_shares:
            assert s["pays"] < s["solo"], (t.id, s["id"])


def test_transporter_paid_full_round_trip():
    d = District.demo()
    for t in ortools_solver.solve(d, 2)["trips"]:
        assert abs(t.earn_out + t.earn_back - t.fare) < 1e-6


def test_ortools_respects_capacity_on_synthetic_districts():
    for seed in (3, 7):
        d = synth.make(seed)
        for t in ortools_solver.solve(d, 1)["trips"]:
            assert t.out_load <= t.vehicle.cap and t.back_load <= t.vehicle.cap


# ---- annealing solvers ----
import random  # noqa: E402

from saathgaadi.solvers import annealing, qubo  # noqa: E402
from saathgaadi.solvers.common import make_router  # noqa: E402


def test_qubo_annealer_energy_is_the_qubo_matrix_energy():
    d = District.demo()
    w = "Tomorrow 5-7 AM"
    loads = [r for r in d.requests if r.window == w]
    q, var, coef = qubo.build(d, w, loads, d.vehicles, make_router(d))
    rng = random.Random(3)
    for _ in range(20):
        a = {i: rng.choice(coef["cand"][i]) for i in range(len(loads))}
        assert abs(qubo.energy_of(a, coef) - q.energy(qubo.x_of(a, var, coef, q.n))) < 1e-6


@pytest.mark.parametrize("solver", [annealing, qubo])
@pytest.mark.parametrize("key", ["jalandhar", "khanna"])
def test_annealers_are_feasible_and_cheap(solver, key):
    d = District.demo(key)
    r = solver.solve(d, 2)
    s = summarize(d, r["trips"], r["unassigned_back"])
    p = s["pooled"]
    assert s["unserved"] == [] and p["late_trips"] == 0 and p["vehicle_clashes"] == 0
    assert p["cost_per_kg"] < 0.7 * s["baseline"]["cost_per_kg"]
    for t in r["trips"]:
        assert t.out_load <= t.vehicle.cap and t.back_load <= t.vehicle.cap
