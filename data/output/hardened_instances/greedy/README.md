# greedy on the hardened instances

Solutions of the greedy baseline (`clipp/solver.py`, `--algorithm greedy`) on the hardened dataset
(PR #25): 75% of street length mandatory, re-sized fleet, only large trucks, alpha 0.4 for the cities
and 0.3 for A–E. They are kept in this folder because the file names are the same as for the earlier
datasets, and `main.py` would write greedy solutions straight into `data/output/`.

```powershell
python scripts/run_greedy.py data/input/hardened_instances/Presheva/instance.txt data/input/hardened_instances/Ulqini/instance.txt `
    --output-dir data/output/hardened_instances/greedy --csv data/output/hardened_instances/greedy/results.csv
python scripts/run_greedy.py data/input/hardened_instances/synthetic/instance_A.txt `
    --output-dir data/output/hardened_instances/synthetic/greedy --csv data/output/hardened_instances/synthetic/greedy/results.csv
```

Every solution is checked by the repository's validator (`clipp/validator.py`) and scored with
`clipp/scoring.py`. All 15 solutions are valid and clean every mandatory street. The scores are
identical to the `greedy` rows of `data/input/hardened_instances/results_hardened.csv` and
`synthetic/results_synthetic_hardened.csv`. The greedy solver is deterministic.

## Cities (`data/input/hardened_instances/<City>/instance.txt`)

| City | Score | Coverage | Efficiency | Mandatory cleaned | Time (s) |
|---|---:|---:|---:|---:|---:|
| Johannesburg | 0.430145 | 0.8519 | 0.1490 | 138615/138615 | 449.5 |
| Ljubljana | 0.439401 | 0.8140 | 0.1897 | 22929/22929 | 52.5 |
| New-York | 0.424715 | 0.8719 | 0.1266 | 124777/124777 | 485.4 |
| Presheva | 0.434050 | 0.8379 | 0.1648 | 600/600 | 0.4 |
| Prishtina | 0.434778 | 0.8235 | 0.1756 | 6025/6025 | 3.4 |
| Shkupi | 0.430046 | 0.8312 | 0.1626 | 12032/12032 | 10.5 |
| Sydney | 0.429665 | 0.8525 | 0.1478 | 217744/217744 | 1631.3 |
| Tirana | 0.438596 | 0.8008 | 0.1971 | 12959/12959 | 14.7 |
| Ulqini | 0.437706 | 0.8177 | 0.1843 | 3340/3340 | 3.4 |
| Vienna | 0.428253 | 0.8647 | 0.1373 | 38461/38461 | 83.1 |

## Synthetic A–E (`data/input/hardened_instances/synthetic/`)

| Instance | Score | Coverage | Efficiency | Mandatory cleaned | Time (s) |
|---|---:|---:|---:|---:|---:|
| instance_A | 0.463918 | 0.4314 | 0.4778 | 16/16 | 0.0 |
| instance_B | 0.387274 | 0.6843 | 0.2600 | 34/34 | 0.1 |
| instance_C | 0.360708 | 0.6513 | 0.2362 | 80/80 | 0.3 |
| instance_D | 0.400235 | 0.5916 | 0.3182 | 184/184 | 1.9 |
| instance_E | 0.374147 | 0.5680 | 0.2911 | 356/356 | 4.1 |

Times were measured on one laptop (Python 3.14, run one after another) and include parsing and validation.

Raw data (one line per run): `results.csv` and `../synthetic/greedy/results.csv`.
