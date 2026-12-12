"""Quantum-inspired solver: load clustering as a QUBO, solved by simulated annealing.

For each pickup window, x[i,k] = 1 means load i rides vehicle k (each load only considers its nearest vehicles
that can carry it). Minimise

    - sum_k sum_{i<j} S_ij x_ik x_jk              Clarke-Wright savings of putting i and j on the same trip
    + sum_ik D_ik x_ik                            share of the drive from vehicle k's village to load i
    + A sum_i (1 - sum_k x_ik)^2                  every load on exactly one vehicle
    + sum_k sum_{i<j} L_ij x_ik x_jk              i and j cannot share a trip inside the pickup window
    + B sum_k (sum_i w_i x_ik + slack_k - C_k)^2  capacity, made exact with binary slack variables

`build` writes this out as an explicit QUBO matrix: the input format of a quantum annealer (e.g. D-Wave).
`anneal` solves it on a CPU the way constrained "digital annealers" do: every move takes a load off one vehicle and
puts it on another (two bit flips at once, so exactly-one always holds) and each vehicle's slack bits are set to
their best value, so the energy it tracks is exactly x^T Q x of the matching bit vector (checked in the tests).
"""
from __future__ import annotations

import math
import random
import time

import numpy as np

from ..domain import PER_KM, District, Load, Vehicle
from .annealing import repair
from .common import finalize, make_router

NEAREST = 6        # vehicles each load may be put on
UNIT_KG = 50       # capacity is encoded in 50 kg steps


class Qubo:
    def __init__(self, n: int):
        self.n = n
        self.Q = np.zeros((n, n))
        self.offset = 0.0

    def lin(self, i: int, v: float):
        self.Q[i, i] += v

    def quad(self, i: int, j: int, v: float):
        if i == j:
            self.Q[i, i] += v
        else:
            a, b = (i, j) if i < j else (j, i)
            self.Q[a, b] += v

    def square(self, terms: list[tuple[int, float]], const: float, weight: float):
        """weight * (sum c_i x_i + const)^2 for binary x (x_i^2 = x_i)."""
        self.offset += weight * const * const
        for a, (i, ci) in enumerate(terms):
            self.lin(i, weight * (ci * ci + 2 * ci * const))
            for j, cj in terms[a + 1:]:
                self.quad(i, j, weight * 2 * ci * cj)

    def energy(self, x: np.ndarray) -> float:
        return float(x @ self.Q @ x) + self.offset


def build(d: District, window: str, loads: list[Load], vehicles: list[Vehicle], route):
    """Returns (QUBO, variable index of each (load, vehicle) pair, coefficient tables for the annealer)."""
    n = len(loads)
    cand = {}
    for i, l in enumerate(loads):
        fit = [k for k, v in enumerate(vehicles) if v.cap >= l.kg] or list(range(len(vehicles)))
        cand[i] = sorted(fit, key=lambda k: d.dist(vehicles[k].base, l.frm))[:NEAREST]
    var = {}
    for i in range(n):
        for k in cand[i]:
            var[(i, k)] = len(var)
    used_k = sorted({k for (_, k) in var})
    slack = {}
    for k in used_k:
        cap_units = vehicles[k].cap // UNIT_KG
        for b in range(max(1, math.ceil(math.log2(cap_units + 1)))):
            slack[(k, b)] = len(var) + len(slack)
    q = Qubo(len(var) + len(slack))

    # savings and window-feasibility between pairs of loads
    S = np.zeros((n, n))
    L = np.zeros((n, n))
    for i in range(n):
        for j in range(i + 1, n):
            a, b = loads[i].frm, loads[j].frm
            S[i, j] = PER_KM * (d.to_mandi(a) + d.to_mandi(b) - d.dist(a, b))
            _, _, late = route(d.mandi, frozenset({a, b}), window)  # vehicle base does not change lateness
            L[i, j] = 1.0 if late > 0.5 else 0.0
    s_max = max(S.max(), 1.0)
    A = 4 * s_max * max(1, n)          # exactly-one-vehicle
    LATE = 2 * s_max * max(1, n)       # cannot share a trip in time
    B = s_max / 2                      # per (50 kg unit)^2 of capacity mismatch

    D = {(i, k): 0.5 * PER_KM * d.dist(vehicles[k].base, loads[i].frm) for (i, k) in var}
    for (i, k), x in var.items():
        q.lin(x, D[(i, k)])
    P = -S + LATE * L
    for (i, k), x in var.items():
        for (j, k2), y in var.items():
            if k2 == k and j > i:
                q.quad(x, y, P[i, j])
    for i in range(n):
        q.square([(var[(i, k)], 1.0) for k in cand[i]], -1.0, A)
    bits = {k: sorted(b for kk, b in slack if kk == k) for k in used_k}
    for k in used_k:
        terms = [(var[(i, k)], loads[i].kg / UNIT_KG) for i in range(n) if (i, k) in var]
        terms += [(slack[(k, b)], float(2 ** b)) for b in bits[k]]
        q.square(terms, -(vehicles[k].cap // UNIT_KG), B)
    coef = {"cand": cand, "P": P, "D": D, "A": A, "B": B, "slack": slack, "bits": bits,
            "w": [l.kg / UNIT_KG for l in loads], "C": {k: vehicles[k].cap // UNIT_KG for k in used_k}}
    return q, var, coef


def x_of(assign: dict[int, int], var: dict, coef: dict, n_vars: int) -> np.ndarray:
    """Bit vector for an assignment, each vehicle's slack bits set to their best value."""
    x = np.zeros(n_vars)
    for i, k in assign.items():
        x[var[(i, k)]] = 1.0
    for k, C in coef["C"].items():
        used = sum(coef["w"][i] for i, kk in assign.items() if kk == k)
        best = _best_slack(used, C, len(coef["bits"][k]))
        for b in coef["bits"][k]:
            x[coef["slack"][(k, b)]] = float((best >> b) & 1)
    return x


def _best_slack(used: float, C: int, nbits: int) -> int:
    return int(min(max(0, round(C - used)), 2 ** nbits - 1))


def _cap_pen(used: float, C: int, B: float, nbits: int) -> float:
    gap = used + _best_slack(used, C, nbits) - C
    return B * gap * gap


def energy_of(assign: dict[int, int], coef: dict) -> float:
    """QUBO energy (minus the constant offset) of an assignment, slack optimised out; exactly-one holds."""
    e = sum(coef["D"][(i, k)] for i, k in assign.items())
    by_k: dict[int, list[int]] = {}
    for i, k in assign.items():
        by_k.setdefault(k, []).append(i)
    for k, items in by_k.items():
        items = sorted(items)
        for a in range(len(items)):
            for b in range(a + 1, len(items)):
                e += coef["P"][items[a], items[b]]
    for k, C in coef["C"].items():
        e += _cap_pen(sum(coef["w"][i] for i in by_k.get(k, [])), C, coef["B"], len(coef["bits"][k]))
    return e


def anneal(coef: dict, n: int, seconds: float, rng: random.Random, reads: int = 4) -> dict[int, int]:
    cand, P, D, w, C, B = coef["cand"], coef["P"], coef["D"], coef["w"], coef["C"], coef["B"]
    nb = {k: len(v) for k, v in coef["bits"].items()}
    Pf = P + P.T
    best_assign, best_e = None, math.inf
    t_start = time.perf_counter()
    for r in range(reads):
        assign = {i: rng.choice(cand[i]) for i in range(n)}
        members: dict[int, set[int]] = {k: set() for k in C}
        used = {k: 0.0 for k in C}
        for i, k in assign.items():
            members[k].add(i)
            used[k] += w[i]
        e = energy_of(assign, coef)
        if e < best_e:
            best_e, best_assign = e, dict(assign)
        scale = max(1.0, float(np.abs(P).max()))
        T0, T1 = scale, scale * 1e-3
        r_start = time.perf_counter()
        r_len = (seconds - (r_start - t_start)) / (reads - r)
        if r_len <= 0:
            break
        T, steps = T0, 0
        while True:
            steps += 1
            if steps % 128 == 0:
                frac = (time.perf_counter() - r_start) / r_len
                if frac >= 1:
                    break
                T = T0 * (T1 / T0) ** frac
            i = rng.randrange(n)
            if len(cand[i]) < 2:
                continue
            a, b = assign[i], rng.choice(cand[i])
            if a == b:
                continue
            delta = D[(i, b)] - D[(i, a)]
            delta += sum(Pf[i, j] for j in members[b]) - sum(Pf[i, j] for j in members[a] if j != i)
            delta += (_cap_pen(used[a] - w[i], C[a], B, nb[a]) - _cap_pen(used[a], C[a], B, nb[a])
                      + _cap_pen(used[b] + w[i], C[b], B, nb[b]) - _cap_pen(used[b], C[b], B, nb[b]))
            if delta <= 0 or rng.random() < math.exp(-delta / T):
                members[a].discard(i)
                members[b].add(i)
                used[a] -= w[i]
                used[b] += w[i]
                assign[i] = b
                e += delta
                if e < best_e - 1e-9:
                    best_e, best_assign = e, dict(assign)
    return best_assign


def solve(d: District, time_limit_s: float = 2.0, seed: int = 11, reads: int = 4) -> dict:
    t0 = time.perf_counter()
    rng = random.Random(seed)
    route = make_router(d)
    windows = list(dict.fromkeys(r.window for r in d.requests))
    per = time_limit_s * 0.8 / max(1, len(windows))
    groups = []
    for w in windows:
        loads = [r for r in d.requests if r.window == w]
        if not loads:
            continue
        t_w = time.perf_counter()
        _, _, coef = build(d, w, loads, d.vehicles, route)
        assign = anneal(coef, len(loads), max(0.05, per - (time.perf_counter() - t_w)), rng, reads)
        chosen: dict[int, list[Load]] = {}
        for i, k in assign.items():
            chosen.setdefault(k, []).append(loads[i])
        groups += [(w, d.vehicles[k], ls) for k, ls in chosen.items()]
    groups = repair(d, route, groups)
    return finalize(d, groups, "qubo", t0, return_seconds=time_limit_s * 0.2)
