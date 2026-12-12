"""Trip distance, fair price split and district-level metrics. Every solver is scored by this one module."""
from __future__ import annotations

from .domain import BACKHAUL_RATE, FEE, FIXED, PER_KM, PREMIUM, SERVICE_MIN, SPEED_KMH, District, Trip, solo_price

MAX_OF_SOLO = 0.95  # a pooled shipper always pays at most 95% of their own solo trip, fee included
MANDI_GRACE = 60  # minutes after the pickup window closes that loads may still reach the mandi


def trip_km(d: District, t: Trip, deadhead: bool) -> tuple[float, float]:
    """Outbound and return km.

    deadhead=False matches the mobile app: the trip starts at the first pickup and ends back there.
    deadhead=True is the honest version: the vehicle starts and ends at its owner's base village.
    """
    home = t.vehicle.base if (deadhead and t.vehicle) else t.stops[0]
    out = d.route_km(([home] if deadhead else []) + t.stops + [d.mandi])
    ret = d.route_km([d.mandi] + t.drops + [home])
    return out, ret


def price(d: District, t: Trip, deadhead: bool = False) -> Trip:
    t.out_km, t.ret_km = trip_km(d, t, deadhead)
    fare = (FIXED + PER_KM * (t.out_km + t.ret_km)) * (1 + PREMIUM)
    ret_cost = fare * (t.ret_km / (t.out_km + t.ret_km))
    bw = [b.kg * d.to_mandi(b.to) for b in t.back]
    BW = sum(bw) or 1.0
    t.back_shares = []
    for b, w in zip(t.back, bw):
        s = solo_price(d.to_mandi(b.to))
        base = min(ret_cost * w / BW, BACKHAUL_RATE * s)
        t.back_shares.append({**b.to_dict(), "km": d.to_mandi(b.to), "solo": s, "share": w / BW,
                              "pays": base * (1 + FEE), "saves": s - base * (1 + FEE), "_base": base})
    t.earn_back = sum(x["_base"] for x in t.back_shares)
    t.earn_out = fare - t.earn_back
    weights = [r.kg * d.to_mandi(r.frm) for r in t.reqs]
    solos = [solo_price(d.to_mandi(r.frm)) for r in t.reqs]
    caps = [MAX_OF_SOLO * s / (1 + FEE) for s in solos]
    base, subsidy = _water_fill(t.earn_out, weights, caps)
    t.shares = []
    for r, w, s, b in zip(t.reqs, weights, solos, base):
        pays = b * (1 + FEE)
        t.shares.append({**r.to_dict(), "km": d.to_mandi(r.frm), "solo": s, "share": b / t.earn_out if t.earn_out else 0.0,
                         "pays": pays, "saves": s - pays, "capped": b >= caps[t.reqs.index(r)] - 1e-6})
    t.subsidy = subsidy
    t.fare = fare
    return t


def _water_fill(total: float, weights: list[float], caps: list[float]) -> tuple[list[float], float]:
    """Split total by weight, but nobody pays above their cap; the excess moves to those below theirs.
    Whatever cannot be placed under any cap is returned as a platform subsidy."""
    pay = [0.0] * len(weights)
    open_ = set(range(len(weights)))
    left = total
    while left > 1e-9 and open_:
        W = sum(weights[i] for i in open_) or 1.0
        over = [i for i in open_ if pay[i] + left * weights[i] / W > caps[i]]
        if not over:
            for i in open_:
                pay[i] += left * weights[i] / W
            left = 0.0
            break
        for i in over:
            left -= caps[i] - pay[i]
            pay[i] = caps[i]
            open_.discard(i)
    return pay, max(0.0, left)


def baseline(d: District, loads: list) -> dict:
    """Today: every load hires the smallest vehicle that fits, and the vehicle drives back empty."""
    caps = sorted({v.cap for v in d.vehicles})
    fit = lambda kg: next((c for c in caps if c >= kg), caps[-1])  # noqa: E731
    km = sum(2 * d.to_mandi(l.village) for l in loads)
    pay = sum(solo_price(d.to_mandi(l.village)) for l in loads)
    kg = sum(l.kg for l in loads)
    return {"trips": len(loads), "km": km, "empty_km": km / 2, "cost_per_kg": pay / kg if kg else 0.0,
            "fill": sum(l.kg / fit(l.kg) for l in loads) / len(loads) / 2 if loads else 0.0, "kg": kg, "paid": pay}


def schedule(d: District, t: Trip) -> dict:
    """Simulate the trip clock. Pickups must happen inside the window; loads must reach the mandi
    within MANDI_GRACE minutes of the window closing. Returns stop times and minutes late."""
    start, end = d.windows.get(t.window, (0, 24 * 60))
    clock, late, times = None, 0.0, []
    prev = None
    for v in t.stops:
        clock = start if prev is None else max(start, clock + d.dist(prev, v) / SPEED_KMH * 60)
        late += max(0.0, clock - end)
        times.append((v, clock))
        clock += SERVICE_MIN
        prev = v
    arrive = clock + d.dist(prev, d.mandi) / SPEED_KMH * 60
    late += max(0.0, arrive - (end + MANDI_GRACE))
    return {"times": times, "arrive_mandi": arrive, "late_min": late}


def summarize(d: District, trips: list[Trip], unassigned_back: list) -> dict:
    """Pooled metrics plus the baseline over the same loads.

    Loads to mandi that no pooled trip could take (e.g. the whole fleet is full that window) fall back
    to a solo trip and are counted at solo cost, so a solver never looks better by dropping loads.
    Return loads not carried are left out of both sides (their shippers simply use their own vehicle).
    """
    served = {r.id for t in trips for r in t.reqs}
    unserved = [r for r in d.requests if r.id not in served]
    carried_back = [b for t in trips for b in t.back]
    loads = list(d.requests) + carried_back
    base = baseline(d, loads)
    fallback = baseline(d, unserved) if unserved else {"km": 0.0, "empty_km": 0.0, "paid": 0.0, "fill": 0.0}
    kg = sum(l.kg for l in loads)
    paid = sum(s["pays"] for t in trips for s in t.shares + t.back_shares) + fallback["paid"]
    fills = [t.fill for t in trips] + ([fallback["fill"]] * len(unserved))
    ours = {"trips": len(trips) + len(unserved), "km": sum(t.out_km + t.ret_km for t in trips) + fallback["km"],
            "empty_km": sum(t.empty_km for t in trips) + fallback["empty_km"], "cost_per_kg": paid / kg if kg else 0.0,
            "fill": sum(fills) / len(fills) if fills else 0.0, "kg": kg, "paid": paid,
            "transporter_earn": sum(t.fare for t in trips), "platform_subsidy": sum(getattr(t, "subsidy", 0.0) for t in trips)}
    sched = [schedule(d, t) for t in trips]
    ours["late_trips"] = sum(1 for x in sched if x["late_min"] > 1.0)
    ours["late_min"] = sum(x["late_min"] for x in sched if x["late_min"] > 1.0)
    seen, clashes = set(), 0
    for t in trips:  # one vehicle cannot run two trips in the same pickup window
        key = (t.vehicle.id, t.window)
        clashes += key in seen
        seen.add(key)
    ours["vehicle_clashes"] = clashes
    return {"baseline": base, "pooled": ours, "unassigned_back": len(unassigned_back),
            "unserved": [r.id for r in unserved], "vehicles_used": len({t.vehicle.id for t in trips})}
