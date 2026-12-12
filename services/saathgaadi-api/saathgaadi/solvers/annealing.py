"""Simulated annealing (classical): assign each load to a vehicle, per pickup window.

State: load -> vehicle. Moves: move one load to another vehicle, or swap two loads between vehicles.
Cost: the same as OR-Tools (trip fee + km including the drive from and back to the owner's village),
with heavy penalties for being late or over capacity. Worse moves are accepted with probability
exp(-delta / T) while T cools geometrically, which lets the search climb out of local optima.
"""
from __future__ import annotations

import math
import random
import time

from ..domain import District, Load, Vehicle
from .common import LATE_PENALTY, finalize, make_router, trip_cost


def _anneal_window(d: District, window: str, loads: list[Load], vehicles: list[Vehicle], route, seconds: float,
                   rng: random.Random) -> list[tuple[str, Vehicle, list[Load]]]:
    V = len(vehicles)
    near = {l.id: sorted(range(V), key=lambda k: d.dist(vehicles[k].base, l.frm))[:6] for l in loads}
    groups: list[list[Load]] = [[] for _ in range(V)]
    cost = [0.0] * V

    def c(k: int) -> float:
        return trip_cost(route, vehicles[k], groups[k], window)

    # greedy start: biggest loads first, each where it adds least cost
    for l in sorted(loads, key=lambda x: -x.kg):
        best, best_k = math.inf, 0
        for k in range(V):
            groups[k].append(l)
            delta = c(k) - cost[k]
            groups[k].pop()
            if delta < best:
                best, best_k = delta, k
        groups[best_k].append(l)
        cost[best_k] = c(best_k)
    where = {l.id: k for k, g in enumerate(groups) for l in g}

    total = sum(cost)
    best_total, best_groups = total, [list(g) for g in groups]
    t_end = time.perf_counter() + seconds
    T0, T1 = 400.0, 2.0
    it = 0
    while True:
        it += 1
        if it % 64 == 0:
            frac = 1 - (t_end - time.perf_counter()) / seconds
            if frac >= 1:
                break
            T = T0 * (T1 / T0) ** frac
        elif it == 1:
            T = T0
        if rng.random() < 0.7 or len(loads) < 2:  # move one load
            l = rng.choice(loads)
            a = where[l.id]
            b = rng.choice(near[l.id]) if rng.random() < 0.7 else rng.randrange(V)
            if a == b:
                continue
            groups[a].remove(l)
            groups[b].append(l)
            ca, cb = c(a), c(b)
            delta = ca + cb - cost[a] - cost[b]
            if delta <= 0 or rng.random() < math.exp(-delta / T):
                cost[a], cost[b], where[l.id] = ca, cb, b
                total += delta
            else:
                groups[b].pop()
                groups[a].append(l)
                continue
        else:  # swap two loads on different vehicles
            l1, l2 = rng.sample(loads, 2)
            a, b = where[l1.id], where[l2.id]
            if a == b:
                continue
            groups[a].remove(l1)
            groups[b].remove(l2)
            groups[a].append(l2)
            groups[b].append(l1)
            ca, cb = c(a), c(b)
            delta = ca + cb - cost[a] - cost[b]
            if delta <= 0 or rng.random() < math.exp(-delta / T):
                cost[a], cost[b], where[l1.id], where[l2.id] = ca, cb, b, a
                total += delta
            else:
                groups[a].remove(l2)
                groups[b].remove(l1)
                groups[a].append(l1)
                groups[b].append(l2)
                continue
        if total < best_total - 1e-6:
            best_total, best_groups = total, [list(g) for g in groups]
    return [(window, vehicles[k], g) for k, g in enumerate(best_groups) if g]


def _ok(route, v: Vehicle, loads: list[Load], window: str) -> bool:
    if not loads:
        return True
    _, _, late = route(v.base, frozenset(l.frm for l in loads), window)
    return late <= 0.5 and sum(l.kg for l in loads) <= v.cap


def repair(d: District, route, groups: list[tuple[str, Vehicle, list[Load]]]) -> list[tuple[str, Vehicle, list[Load]]]:
    """Make every trip on time and within capacity.

    Loads are taken off any trip that breaks a rule (the one whose removal helps most first), then each is put back
    wherever it fits at least cost: another trip in the same window, or a vehicle that is free in that window.
    Only a load that fits nowhere is left out (it falls back to a solo trip)."""
    fixed: dict[tuple[str, str], tuple[str, Vehicle, list[Load]]] = {}
    loose: list[tuple[str, Load]] = []
    for window, v, loads in groups:
        loads = list(loads)
        while loads and not _ok(route, v, loads, window):
            worst = min(loads, key=lambda l: trip_cost(route, v, [x for x in loads if x is not l], window))
            loads.remove(worst)
            loose.append((window, worst))
        key = (window, v.id)
        if key in fixed:  # same vehicle twice in one window: merge if it still works, else re-insert
            merged = fixed[key][2] + loads
            if _ok(route, v, merged, window):
                fixed[key] = (window, v, merged)
            else:
                loose += [(window, l) for l in loads]
        else:
            fixed[key] = (window, v, loads)
    for window, l in sorted(loose, key=lambda wl: -wl[1].kg):
        best, best_cost = None, float("inf")
        for v in d.vehicles:
            cur = fixed.get((window, v.id), (window, v, []))[2]
            new = cur + [l]
            if not _ok(route, v, new, window):
                continue
            extra = trip_cost(route, v, new, window) - trip_cost(route, v, cur, window)
            if extra < best_cost:
                best, best_cost = v, extra
        if best is not None:
            cur = fixed.get((window, best.id), (window, best, []))[2]
            fixed[(window, best.id)] = (window, best, cur + [l])
    return [g for g in fixed.values() if g[2]]


def solve(d: District, time_limit_s: float = 2.0, seed: int = 7) -> dict:
    t0 = time.perf_counter()
    rng = random.Random(seed)
    route = make_router(d)
    windows = list(dict.fromkeys(r.window for r in d.requests))
    per = time_limit_s * 0.8 / max(1, len(windows))
    groups = []
    for w in windows:
        groups += _anneal_window(d, w, [r for r in d.requests if r.window == w], d.vehicles, route, per, rng)
    groups = repair(d, route, groups)
    return finalize(d, groups, "annealing", t0, return_seconds=time_limit_s * 0.2)


__all__ = ["solve", "LATE_PENALTY"]
