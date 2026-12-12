"""OR-Tools solver: real vehicles from their home villages, capacity, pickup time windows, perishability,
then a second routing pass that fills each vehicle's way home with return loads.

Cost units are Rs x 10 (integers for the solver).
"""
from __future__ import annotations

import math
import time

from ortools.constraint_solver import pywrapcp, routing_enums_pb2

from ..domain import BACKHAUL_RATE, FIXED, PER_KM, SERVICE_MIN, SPEED_KMH, District, Load, Trip, solo_price
from ..evaluate import price

U = 10                    # cost units per rupee
UNSERVED = 10_000_000     # penalty for leaving a load to mandi behind (only when no vehicle can take it)
PERISH_COEF = 5           # cost units per minute a perishable load is picked up earlier than needed
PERISH_SLACK = 30         # minutes before the window closes that a perishable pickup is "on time"
MANDI_GRACE = 60          # minutes after the pickup window closes that loads may still reach the mandi


def _minutes(km: float) -> int:
    # round travel time up, so the solver's clock is never more optimistic than the real one
    return int(math.ceil(km / SPEED_KMH * 60))


def _outbound(d: District, window: str, loads: list[Load], limit_s: float) -> list[Trip]:
    vehicles = d.vehicles
    V = len(vehicles)
    start, end = d.windows.get(window, (0, 24 * 60))
    # node 0: mandi (every route ends here); 1..V: vehicle home villages; then one node per load
    places = [d.mandi] + [v.base for v in vehicles] + [l.frm for l in loads]
    n = len(places)
    km = [[d.dist(a, b) for b in places] for a in places]
    mgr = pywrapcp.RoutingIndexManager(n, V, list(range(1, V + 1)), [0] * V)
    rt = pywrapcp.RoutingModel(mgr)

    def cost_cb(i, j):
        return int(round(PER_KM * km[mgr.IndexToNode(i)][mgr.IndexToNode(j)] * U))
    rt.SetArcCostEvaluatorOfAllVehicles(rt.RegisterTransitCallback(cost_cb))
    # using a vehicle costs the trip fee plus its drive home from the mandi
    for k, v in enumerate(vehicles):
        rt.SetFixedCostOfVehicle(int(round((FIXED + PER_KM * d.dist(d.mandi, v.base)) * U)), k)

    def demand_cb(i):
        node = mgr.IndexToNode(i)
        return loads[node - 1 - V].kg if node > V else 0
    rt.AddDimensionWithVehicleCapacity(rt.RegisterUnaryTransitCallback(demand_cb), 0, [v.cap for v in vehicles], True, "kg")

    def time_cb(i, j):
        a, b = mgr.IndexToNode(i), mgr.IndexToNode(j)
        return _minutes(km[a][b]) + (SERVICE_MIN if a > V else 0)
    rt.AddDimension(rt.RegisterTransitCallback(time_cb), 120, 24 * 60, False, "time")
    tdim = rt.GetDimensionOrDie("time")
    for k in range(V):
        tdim.CumulVar(rt.Start(k)).SetRange(max(0, start - 120), end)
        tdim.CumulVar(rt.End(k)).SetRange(start, end + MANDI_GRACE)
    for j, l in enumerate(loads):
        idx = mgr.NodeToIndex(1 + V + j)
        tdim.CumulVar(idx).SetRange(start, end)
        if l.perishable:
            tdim.SetCumulVarSoftLowerBound(idx, end - PERISH_SLACK, PERISH_COEF)
        rt.AddDisjunction([idx], UNSERVED)

    p = pywrapcp.DefaultRoutingSearchParameters()
    p.first_solution_strategy = routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
    p.local_search_metaheuristic = routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
    p.time_limit.FromMilliseconds(int(limit_s * 1000))
    sol = rt.SolveWithParameters(p)
    if sol is None:
        raise RuntimeError(f"OR-Tools found no solution for window {window}")

    trips = []
    for k, v in enumerate(vehicles):
        idx, reqs = rt.Start(k), []
        while not rt.IsEnd(idx):
            node = mgr.IndexToNode(idx)
            if node > V:
                reqs.append(loads[node - 1 - V])
            idx = sol.Value(rt.NextVar(idx))
        if reqs:
            stops = list(dict.fromkeys(r.frm for r in reqs))
            trips.append(Trip(window=window, reqs=reqs, vehicle=v, stops=stops))
    return trips


def _return_leg(d: District, trips: list[Trip], backhauls: list[Load], limit_s: float) -> list[Load]:
    """Every pooled vehicle is at the mandi and must drive home; put return loads on the way."""
    if not trips or not backhauls:
        return list(backhauls)
    T = len(trips)
    # node 0: mandi; 1..T: each vehicle's home; then one node per return load
    places = [d.mandi] + [t.vehicle.base for t in trips] + [b.to for b in backhauls]
    km = [[d.dist(a, b) for b in places] for a in places]
    mgr = pywrapcp.RoutingIndexManager(len(places), T, [0] * T, list(range(1, T + 1)))
    rt = pywrapcp.RoutingModel(mgr)
    cb = rt.RegisterTransitCallback(lambda i, j: int(round(PER_KM * km[mgr.IndexToNode(i)][mgr.IndexToNode(j)] * U)))
    rt.SetArcCostEvaluatorOfAllVehicles(cb)

    def demand_cb(i):
        node = mgr.IndexToNode(i)
        return backhauls[node - 1 - T].kg if node > T else 0
    rt.AddDimensionWithVehicleCapacity(rt.RegisterUnaryTransitCallback(demand_cb), 0, [t.vehicle.cap for t in trips], True, "kg")
    for j, b in enumerate(backhauls):
        # leave a return load out only if the detour costs more than its shipper would pay
        rt.AddDisjunction([mgr.NodeToIndex(1 + T + j)], int(round(BACKHAUL_RATE * solo_price(d.to_mandi(b.to)) * U)))

    p = pywrapcp.DefaultRoutingSearchParameters()
    p.first_solution_strategy = routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
    p.local_search_metaheuristic = routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
    p.time_limit.FromMilliseconds(int(limit_s * 1000))
    sol = rt.SolveWithParameters(p)
    carried = set()
    for k, t in enumerate(trips):
        idx, drops = sol.Value(rt.NextVar(rt.Start(k))), []
        while not rt.IsEnd(idx):
            b = backhauls[mgr.IndexToNode(idx) - 1 - T]
            t.back.append(b)
            carried.add(b.id)
            drops.append(b.to)
            idx = sol.Value(rt.NextVar(idx))
        t.drops = [v for v in dict.fromkeys(drops) if v != t.vehicle.base] + ([t.vehicle.base] if t.vehicle.base in drops else [])
    return [b for b in backhauls if b.id not in carried]


def solve(d: District, time_limit_s: float = 2.0, deadhead: bool = True) -> dict:
    t0 = time.perf_counter()
    windows = list(dict.fromkeys(r.window for r in d.requests))
    per_stage = time_limit_s / (len(windows) + 1)
    trips: list[Trip] = []
    for w in windows:
        trips += _outbound(d, w, [r for r in d.requests if r.window == w], per_stage)
    unassigned = _return_leg(d, trips, list(d.backhauls), per_stage)
    for i, t in enumerate(trips):
        t.id = f"T{i + 1}"
        t.queue = [t.vehicle] + sorted((v for v in d.vehicles if v.id != t.vehicle.id and v.cap >= max(t.out_load, t.back_load)),
                                       key=lambda v: d.dist(v.base, t.stops[0]))
        price(d, t, deadhead)
    return {"solver": "ortools", "trips": trips, "unassigned_back": unassigned, "ms": (time.perf_counter() - t0) * 1000}
