# Results on the hardened instances

Solutions of the DP algorithms on the hardened dataset (PR #25): 75% of street length mandatory,
re-sized fleet, only large trucks, alpha 0.4 for the cities. They are kept in this separate folder
because the file names are the same as for the earlier datasets.

Every solution was checked by both validators (`clipp/validator.py` and `clipp/dp/objective.py`):

```powershell
python scripts/run_realistic.py --algorithm dp-memo --dataset hardened             # 10 cities
python scripts/run_realistic.py --algorithm dp-memo --dataset hardened-synthetic   # A-E
python scripts/validate_solution.py --algorithm dp_memo --dataset hardened         # re-check saved files
```

Score (time in seconds). All 45 solutions are valid and clean every mandatory street.
The scores are identical (to 1e-6) to the reference runs in
`data/input/hardened_instances/results_hardened.csv` and `synthetic/results_synthetic_hardened.csv`.

## Cities (`data/input/hardened_instances/<City>/instance.txt`)

| City | Vehicles / T (s) | Mandatory cleaned | dp-simple | dp-memo | dp-memo-ls |
|---|---:|---:|---:|---:|---:|
| Johannesburg | 129 / 345145 | 138615/138615 | 0.483827 (14.2) | 0.483827 (12.1) | 0.483827 (12.5) |
| Ljubljana | 30 / 111500 | 22929/22929 | 0.484929 (1.9) | 0.484929 (2.2) | 0.484929 (2.0) |
| New-York | 147 / 306174 | 124777/124777 | 0.482947 (11.5) | 0.482947 (12.2) | 0.482947 (11.5) |
| Presheva | 5 / 8805 | 600/600 | 0.479124 (1.7) | 0.479124 (11.9) | 0.479124 (223.3) |
| Prishtina | 17 / 42474 | 6025/6025 | 0.481872 (0.4) | 0.481872 (0.3) | 0.481872 (0.3) |
| Shkupi | 25 / 64997 | 12032/12032 | 0.482030 (0.8) | 0.482030 (0.8) | 0.482030 (0.8) |
| Sydney | 169 / 480484 | 217744/217744 | 0.483071 (22.6) | 0.483071 (23.7) | 0.483071 (23.3) |
| Tirana | 24 / 74938 | 12959/12959 | 0.481338 (0.8) | 0.481338 (1.0) | 0.481338 (1.0) |
| Ulqini | 12 / 30714 | 3340/3340 | 0.484395 (0.2) | 0.484395 (0.2) | 0.484395 (0.2) |
| Vienna | 57 / 146378 | 38461/38461 | 0.484193 (2.9) | 0.484193 (3.0) | 0.484193 (3.1) |

On every city the three solvers reach the same score, which equals the structural cap of
0.479–0.485 computed in `data/input/hardened_instances/README.md`. The dataset therefore no
longer separates the DP variants by score, only by run time.

## Synthetic A–E (`data/input/hardened_instances/synthetic/`, alpha 0.3, all-L fleet)

| Instance | Vehicles / T (s) | Mandatory cleaned | dp-simple | dp-memo | dp-memo-ls |
|---|---:|---:|---:|---:|---:|
| instance_A | 4 / 52452 | 16/16 | 0.491138 (0.0) | 0.491138 (0.1) | 0.491138 (0.1) |
| instance_B | 5 / 90000 | 34/34 | 0.422283 (0.0) | 0.422283 (0.3) | 0.422283 (0.7) |
| instance_C | 6 / 130000 | 80/80 | 0.428655 (0.1) | 0.428655 (1.3) | 0.428655 (2.7) |
| instance_D | 9 / 220000 | 184/184 | 0.459810 (0.3) | 0.459810 (3.2) | 0.459810 (9.8) |
| instance_E | 12 / 225514 | 356/356 | 0.428155 (1.9) | 0.438126 (11.2) | 0.440342 (20.3) |

## `data/input/syntetic_generated/` (A–E with halved T)

Commit 6949c15 also halved T in `data/input/syntetic_generated/instance_[A-E].txt` (alpha and the
mixed fleet unchanged). No DP solver finds a valid solution there (`syntetic_generated/results.csv`):

* instance A is infeasible: mandatory streets 1, 4, 21 and 28 cannot be reached and returned from
  within T (depot -> street -> depot already exceeds T), so no solver can produce a valid solution;
* instances B–E: the Split DP finds no feasible split for any tour. This is a solver failure,
  not a proof of infeasibility.

Raw data (one line per run): `results.csv`, `synthetic/results.csv`, `syntetic_generated/results.csv`.
