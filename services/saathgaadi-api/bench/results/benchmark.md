# Pooling benchmark: 30 random districts (+ Kolar demo), 3 s per solve

Baseline: every load hires the smallest vehicle that fits and drives back empty.
Pooled km include the drive from each owner's home village. Loads no pooled vehicle can take fall back to a solo trip at solo cost. Late = a pickup outside its window, or arrival at the mandi more than 60 min after the window closes.

| Metric (mean ± sd across districts) | Sweep heuristic | OR-Tools | Simulated annealing | QUBO annealing |
|---|---|---|---|---|
| Cost per kg vs solo trips (% lower) | 53.1 ± 7.8 | 57.2 ± 7.0 | 56.9 ± 7.3 | 54.8 ± 7.6 |
| Vehicle km vs solo trips (% lower) | 53.4 ± 8.4 | 58.2 ± 7.9 | 58.1 ± 7.9 | 54.1 ± 8.5 |
| Trips vs solo trips (% fewer) | 80.5 ± 3.8 | 75.8 ± 5.1 | 75.9 ± 5.2 | 73.7 ± 6.2 |
| Fill rate, out + back (%) (solo: 26.9) | 62.0 ± 6.0 | 61.9 ± 7.7 | 62.2 ± 8.7 | 57.2 ± 7.6 |
| Late trips | 40 of 228 | 0 of 300 | 0 of 299 | 0 of 326 |
| Same vehicle booked twice in one window | 70 | 0 | 0 | 0 |
| Loads to mandi sent solo (no pooled vehicle free) | 0 of 799 | 8 of 799 | 10 of 799 | 17 of 799 |
| Return loads carried | 405 of 463 | 457 of 463 | 456 of 463 | 453 of 463 |
| Platform subsidy (share of what shippers pay) | 0.80% | 2.77% | 2.23% | 6.19% |
| Solve time (ms) | 3.9 ± 2.4 | 3007.5 ± 2.1 | 3007.8 ± 3.8 | 3006.1 ± 4.3 |
