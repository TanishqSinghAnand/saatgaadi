"""Shared pieces for the annealing solvers: route one group of loads for one vehicle, cost it the same way
OR-Tools is costed, and finish a plan (return loads, offer queue, prices) with the same code for every solver."""
from __future__ import annotations

import itertools
import time
from functools import lru_cache

from ..domain import FIXED, PER_KM, SERVICE_MIN, SPEED_KMH, District, Load, Trip, Vehicle
from ..evaluate import MANDI_GRACE, price

LATE_PENALTY = 200.0     # Rs per minute late: high enough that the annealer treats windows as hard
OVERCAP_PENALTY = 50.0   # Rs per kg over a vehicle's capacity
BRUTE_FORCE_MAX = 6      # villages: below this, try every pickup order


def _late(d: District, order: tuple[str, ...], window: str) -> float:
    start, end = d.windows.get(window, (0, 24 * 60))
    clock, late, prev = float(start), 0.0, None
    for v in order:
        if prev is not None:
            clock = max(start, clock + d.dist(prev, v) / SPEED_KMH * 60)
        late += max(0.0, clock - end)
        clock += SERVICE_MIN
        prev = v
    arrive = clock + d.dist(prev, d.mandi) / SPEED_KMH * 60
    return late + max(0.0, arrive - (end + MANDI_GRACE))


def make_router(d: District):
    """Returns route(base, villages, window) -> (order, km, late_min), memoised per district."""

    @lru_cache(maxsize=200_000)
    def route(base: str, villages: frozenset, window: str) -> tuple[tuple[str, ...], float, float]:
        vs = list(villages)
        home = d.dist(d.mandi, base)

        def km(order):
            return d.dist(base, order[0]) + d.route_km(list(order) + [d.mandi]) + home

        if len(vs) <= BRUTE_FORCE_MAX:
            cands = itertools.permutations(vs)
        else:  # nearest neighbour from the farthest village, then 2-opt
            order = [max(vs, key=d.to_mandi)]
            rest = set(vs) - {order[0]}
            while rest:
                nxt = min(rest, key=lambda v: d.dist(order[-1], v))
                order.append(nxt)
                rest.discard(nxt)
            improved = True
            while improved:
                improved = False
                for i in range(len(order) - 1):
                    for j in range(i + 2, len(order) + 1):
                        new = order[:i] + order[i:j][::-1] + order[j:]
                        if km(new) < km(order) - 1e-9:
                            order, improved = new, True
            cands = [tuple(order)]
        best = None
        for order in cands:
            late, k = _late(d, order, window), km(order)
            key = (late > 0.5, late, k)  # on time first, then shortest
            if best is None or key < best[0]:
                best = (key, tuple(order), k, late)
        return best[1], best[2], best[3]

    return route


def trip_cost(route, v: Vehicle, loads: list[Load], window: str) -> float:
    if not loads:
        return 0.0
    _, km, late = route(v.base, frozenset(l.frm for l in loads), window)
    over = max(0, sum(l.kg for l in loads) - v.cap)
    return FIXED + PER_KM * km + LATE_PENALTY * late + OVERCAP_PENALTY * over


def finalize(d: District, groups: list[tuple[str, Vehicle, list[Load]]], solver: str, t0: float,
             return_seconds: float = 0.5) -> dict:
    """groups: (window, vehicle, loads) per trip -> priced trips with return loads, the same way as OR-Tools."""
    from .ortools_solver import _return_leg  # same return-leg routing for every solver

    route = make_router(d)
    trips = []
    for window, v, loads in groups:
        if not loads:
            continue
        order, _, _ = route(v.base, frozenset(l.frm for l in loads), window)
        rank = {vil: i for i, vil in enumerate(order)}
        trips.append(Trip(window=window, reqs=sorted(loads, key=lambda l: rank[l.frm]), vehicle=v, stops=list(order)))
    unassigned = _return_leg(d, trips, list(d.backhauls), return_seconds)
    for i, t in enumerate(trips):
        t.id = f"T{i + 1}"
        t.queue = [t.vehicle] + sorted((x for x in d.vehicles if x.id != t.vehicle.id and x.cap >= max(t.out_load, t.back_load)),
                                       key=lambda x: d.dist(x.base, t.stops[0]))
        price(d, t, deadhead=True)
    return {"solver": solver, "trips": trips, "unassigned_back": unassigned, "ms": (time.perf_counter() - t0) * 1000}
