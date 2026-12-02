# dp-simple on the hardened instances

Solutions of the dynamic-programming solver `dp-simple` (Solution A, `clipp/dp/simple.py`) on the hardened
dataset (PR #25): 75% of street length mandatory, re-sized fleet, only large trucks, alpha 0.4 for the cities.
They are kept in this separate folder because the file names are the same as for the earlier datasets.

```powershell
python scripts/run_dp.py data/input/hardened_instances/Presheva/instance.txt data/input/hardened_instances/Ulqini/instance.txt `
    --output-dir data/output/hardened_instances/dp_simple --csv data/output/hardened_instances/results.csv
python scripts/run_dp.py data/input/hardened_instances/synthetic/instance_A.txt `
    --output-dir data/output/hardened_instances/synthetic/dp_simple --csv data/output/hardened_instances/synthetic/results.csv
```

Every solution is checked by the repository's validator (`clipp/validator.py`) and by the independent
validator in `clipp/dp/objective.py`. The upper bound is the provable bound from `clipp/dp/bounds.py`; where it
equals the score, the solution is optimal. All 15 solutions are valid and clean every mandatory street. The
scores are identical to the `dp-simple` rows of `data/input/hardened_instances/results_hardened.csv` and
`synthetic/results_synthetic_hardened.csv`.

## Cities (`data/input/hardened_instances/<City>/instance.txt`)

| City | Vehicles | T (s) | Score | Upper bound | Gap | Time (s) |
|---|---:|---:|---:|---:|---:|---:|
| Johannesburg | 129 | 345145 | 0.483827 | 0.483827 | 0% | 13.6 |
| Ljubljana | 30 | 111500 | 0.484929 | 0.484929 | 0% | 1.9 |
| New-York | 147 | 306174 | 0.482947 | 0.482947 | 0% | 12.4 |
| Presheva | 5 | 8805 | 0.479124 | 0.479124 | 0% | 1.2 |
| Prishtina | 17 | 42474 | 0.481872 | 0.481872 | 0% | 0.4 |
| Shkupi | 25 | 64997 | 0.482030 | 0.482030 | 0% | 0.8 |
| Sydney | 169 | 480484 | 0.483071 | 0.483071 | 0% | 25.1 |
| Tirana | 24 | 74938 | 0.481338 | 0.481338 | 0% | 0.9 |
| Ulqini | 12 | 30714 | 0.484395 | 0.484395 | 0% | 0.2 |
| Vienna | 57 | 146378 | 0.484193 | 0.484193 | 0% | 3.3 |

## Synthetic A–E (`data/input/hardened_instances/synthetic/`, alpha 0.3, all-L fleet)

| Instance | Vehicles | T (s) | Score | Upper bound | Gap | Time (s) |
|---|---:|---:|---:|---:|---:|---:|
| instance_A | 4 | 52452 | 0.491138 | 0.491138 | 0% | 0.0 |
| instance_B | 5 | 90000 | 0.422283 | 0.422283 | 0% | 0.0 |
| instance_C | 6 | 130000 | 0.428655 | 0.428655 | 0% | 0.1 |
| instance_D | 9 | 220000 | 0.459810 | 0.459810 | 0% | 0.3 |
| instance_E | 12 | 225514 | 0.428155 | 0.445273 | 3.8% | 1.2 |

`dp-simple` is provably optimal on 14 of the 15 instances. Only instance E leaves a gap.

## `data/input/syntetic_generated/` (A–E with halved T)

Commit 6949c15 also halved T in `data/input/syntetic_generated/instance_[A-E].txt` (alpha and the mixed fleet
unchanged). `dp-simple` finds no valid solution there (`syntetic_generated/results.csv`):

* instance A is infeasible: mandatory streets 1, 4, 21 and 28 cannot be reached and returned from within T
  (depot -> street -> depot already exceeds T), so no solver can produce a valid solution;
* instances B–E: the Split DP finds no feasible split for any tour. This is a solver failure, not a proof of
  infeasibility.

Raw data (one line per run): `results.csv`, `synthetic/results.csv`, `syntetic_generated/results.csv`.
