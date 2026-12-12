"""Sweep heuristic: a straight port of the mobile app's engine.js, kept as the reference solver."""
from __future__ import annotations

import time

from ..domain import FIXED, PER_KM, District, Load, Trip
from ..evaluate import price

MAX_ANGLE = 55.0      # degrees: keep pooled pickups in one direction
MERGE_MIN_SAVING = 150.0
BACKHAUL_MAX_DETOUR = 18.0


def _ang_diff(a: float, b: float) -> float:
    d = abs(a - b) % 360
    return 360 - d if d > 180 else d


def order_pickups(d: District, reqs: list[Load]) -> list[str]:
    """Farthest village first, then nearest-neighbour toward the mandi."""
    villages = list(dict.fromkeys(r.frm for r in reqs))
    villages.sort(key=lambda v: -d.to_mandi(v))
    out = [villages.pop(0)]
    while villages:
        last = out[-1]
        villages.sort(key=lambda v: d.dist(last, v))
        out.append(villages.pop(0))
    return out


def order_return(d: District, back: list[Load], home: str) -> list[str]:
    vs = list(dict.fromkeys(b.to for b in back))
    vs.sort(key=d.to_mandi)
    return [v for v in vs if v != home] + ([home] if home in vs else [])


def _load(rs: list[Load]) -> int:
    return sum(r.kg for r in rs)


def _out_km(d: District, reqs: list[Load]) -> float:
    return d.route_km(order_pickups(d, reqs) + [d.mandi]) if reqs else 0.0


def _cost(d: District, reqs: list[Load]) -> float:
    stops = order_pickups(d, reqs)
    return FIXED + PER_KM * (d.route_km(stops + [d.mandi]) + d.dist(d.mandi, stops[0]))


def solve(d: District, deadhead: bool = False) -> dict:
    t0 = time.perf_counter()
    cap = max(v.cap for v in d.vehicles)
    trips: list[Trip] = []
    windows = list(dict.fromkeys(r.window for r in d.requests))

    # 1. sweep by direction, opening a new trip when full or when the direction turns too far
    for w in windows:
        rs = sorted((r for r in d.requests if r.window == w), key=lambda r: d.angle(r.frm))
        cur = None
        for r in rs:
            if cur is None or _load(cur.reqs) + r.kg > cap or _ang_diff(d.angle(cur.reqs[0].frm), d.angle(r.frm)) > MAX_ANGLE:
                cur = Trip(window=w, reqs=[])
                trips.append(cur)
            cur.reqs.append(r)

    # 2. local search: move single loads between trips when total outbound km drops
    improved, passes = True, 0
    while improved and passes < 20:
        improved, passes = False, passes + 1
        for a in trips:
            for r in list(a.reqs):
                if len(a.reqs) == 1:
                    continue
                for b in trips:
                    if a is b or b.window != a.window or _load(b.reqs) + r.kg > cap:
                        continue
                    before = _out_km(d, a.reqs) + _out_km(d, b.reqs)
                    a.reqs.remove(r)
                    b.reqs.append(r)
                    after = _out_km(d, a.reqs) + _out_km(d, b.reqs)
                    if after < before - 0.5:
                        improved = True
                        break
                    b.reqs.pop()
                    a.reqs.append(r)

    # 3. merge nearby trips when one vehicle is cheaper than two
    merged = True
    while merged:
        merged = False
        for a in trips:
            for b in trips:
                if a is b or a.window != b.window or _load(a.reqs) + _load(b.reqs) > cap:
                    continue
                if _cost(d, a.reqs + b.reqs) < _cost(d, a.reqs) + _cost(d, b.reqs) - MERGE_MIN_SAVING:
                    a.reqs = a.reqs + b.reqs
                    trips.remove(b)
                    merged = True
                    break
            if merged:
                break

    # 4. return loads: each goes on the trip whose way home it fits best
    unassigned = []
    for bh in sorted(d.backhauls, key=lambda b: -b.kg):
        best, best_extra = None, float("inf")
        for t in trips:
            if _load(t.back) + bh.kg > cap:
                continue
            home = order_pickups(d, t.reqs)[0]
            extra = d.dist(d.mandi, bh.to) + d.dist(bh.to, home) - d.dist(d.mandi, home)
            if extra < best_extra:
                best, best_extra = t, extra
        if best is not None and best_extra < BACKHAUL_MAX_DETOUR:
            best.back.append(bh)
        else:
            unassigned.append(bh)

    # 5. vehicles: nearest that fits, preferring the smallest (50 kg spare ~ 1 km)
    used: set[str] = set()
    for i, t in enumerate(trips):
        t.id = f"T{i + 1}"
        t.stops = order_pickups(d, t.reqs)
        t.drops = order_return(d, t.back, t.stops[0])
        need = max(_load(t.reqs), _load(t.back))
        t.queue = sorted((v for v in d.vehicles if v.cap >= need),
                         key=lambda v: d.dist(v.base, t.stops[0]) + (v.cap - need) / 50)
        t.vehicle = next((v for v in t.queue if v.id not in used), t.queue[0])
        used.add(t.vehicle.id)
        price(d, t, deadhead)

    return {"solver": "heuristic", "trips": trips, "unassigned_back": unassigned, "ms": (time.perf_counter() - t0) * 1000}
