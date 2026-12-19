# Saved solutions under the extended objectives and constraints

Evaluation of the saved solutions of the other algorithms with the objective
variants and the constraints of the extended problem
(`clipp/extended/objectives.py`, `clipp/extended/constraints.py`; definitions
in `docs/extended-problem-specification.md`). No new solutions are computed
here: the existing ones are scored on operational cost, CO2 emissions and
workload balance next to the original CLIPP score, and checked against the
new constraints of the extended test instances.

```powershell
python scripts/evaluate_extended.py --cities                # hardened A-E and cities -> hardened.csv
python scripts/evaluate_extended.py --dataset realistic     # realistic cities -> realistic.csv
python scripts/evaluate_extended.py --cities --default-parameters --output defaults.csv
python -m unittest tests.test_extended_objectives tests.test_extended_constraints
```

Every solution is checked by the repository's validator (`clipp/validator.py`)
before it is evaluated. All 105 solutions are valid. With the default
parameters (`--default-parameters`) the combined score equals the original
score for every one of them, which confirms that the extension keeps the
original objective.

Eleven instances have an extended parameter file in
`data/input/extended_instances/` (hardened A–E, Presheva, Prishtina, Ulqini;
realistic Presheva, Prishtina, Ulqini). The other cities use the defaults: no
new constraint applies to them and their combined and final scores equal the
original score. Cost, CO2 and imbalance use the same vehicle rates in both
cases, so the first three tables hold for every instance. Cost and CO2 are in
euro and kg per shift; imbalance is the difference between the longest and
the shortest work time in the fleet (s).

The solutions directly in `data/output/<algorithm>/` are not evaluated: they
were made before commit 6949c15 changed the time limits of
`data/input/syntetic_generated/`, and they exceed the current limits.

## Hardened cities (`data/input/hardened_instances/<City>/instance.txt`, all-L fleet)

`dp-simple`, `dp-memo` and `dp-memo-ls` give the same values on every city
except Presheva, where `dp-simple` costs 925 euro and emits 254 kg. `greedy`
and `preprocessing` give the same values everywhere. DP stands for `dp-memo`.

| City | Score DP | Score greedy | Cost DP (euro) | Cost greedy (euro) | CO2 DP (kg) | CO2 greedy (kg) | Imbalance DP (s) | Imbalance greedy (s) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Johannesburg | 0.4838 | 0.4301 | 92,134 | 128,355 | 44,168 | 64,308 | 345,105 | 345,145 |
| Ljubljana | 0.4849 | 0.4394 | 12,988 | 19,720 | 5,515 | 8,528 | 111,487 | 78,956 |
| New-York | 0.4829 | 0.4247 | 77,316 | 107,360 | 35,203 | 52,787 | 306,069 | 306,174 |
| Presheva | 0.4791 | 0.4340 | 920 | 1,090 | 251 | 328 | 8,773 | 3,278 |
| Prishtina | 0.4819 | 0.4348 | 4,686 | 6,208 | 1,694 | 2,377 | 42,429 | 28,961 |
| Shkupi | 0.4820 | 0.4300 | 8,425 | 11,666 | 3,348 | 4,800 | 64,975 | 63,557 |
| Sydney | 0.4831 | 0.4297 | 148,330 | 222,620 | 71,963 | 110,135 | 480,464 | 480,484 |
| Tirana | 0.4813 | 0.4386 | 7,119 | 9,814 | 2,631 | 3,828 | 74,921 | 53,826 |
| Ulqini | 0.4844 | 0.4377 | 4,626 | 6,343 | 1,862 | 2,629 | 30,671 | 21,475 |
| Vienna | 0.4842 | 0.4283 | 25,081 | 35,459 | 10,730 | 16,487 | 146,277 | 146,371 |

## Hardened synthetic A–E (`data/input/hardened_instances/synthetic/`, all-L fleet)

`preprocessing` gives the same values as `greedy`.

| Instance | Algorithm | Score | Cost (euro) | CO2 (kg) | Imbalance (s) |
|---|---|---:|---:|---:|---:|
| instance_A | dp-simple | 0.4911 | 3,555 | 1,784 | 2,660 |
| instance_A | dp-memo | 0.4911 | 3,555 | 1,784 | 2,660 |
| instance_A | dp-memo-ls | 0.4911 | 3,555 | 1,784 | 2,660 |
| instance_A | greedy | 0.4639 | 3,497 | 1,715 | 11,183 |
| instance_B | dp-simple | 0.4223 | 6,748 | 3,569 | 24,710 |
| instance_B | dp-memo | 0.4223 | 6,814 | 3,599 | 33,929 |
| instance_B | dp-memo-ls | 0.4223 | 6,814 | 3,599 | 33,929 |
| instance_B | greedy | 0.3873 | 6,474 | 3,381 | 37,453 |
| instance_C | dp-simple | 0.4287 | 13,007 | 7,282 | 12,867 |
| instance_C | dp-memo | 0.4287 | 12,756 | 7,169 | 36,351 |
| instance_C | dp-memo-ls | 0.4287 | 12,756 | 7,169 | 36,351 |
| instance_C | greedy | 0.3607 | 10,936 | 6,038 | 57,820 |
| instance_D | dp-simple | 0.4598 | 32,369 | 18,098 | 24,353 |
| instance_D | dp-memo | 0.4598 | 27,361 | 15,844 | 216,119 |
| instance_D | dp-memo-ls | 0.4598 | 27,361 | 15,844 | 216,119 |
| instance_D | greedy | 0.4002 | 25,078 | 14,314 | 103,417 |
| instance_E | dp-simple | 0.4282 | 45,638 | 26,342 | 5,601 |
| instance_E | dp-memo | 0.4381 | 46,006 | 27,044 | 1,916 |
| instance_E | dp-memo-ls | 0.4403 | 45,793 | 26,997 | 2,811 |
| instance_E | greedy | 0.3741 | 40,136 | 23,488 | 132,138 |

## Realistic cities (`data/input/realistic_instances/<City>/instance.txt`, mixed S/M/L fleet)

`dp-simple`, `dp-memo` and `dp-memo-ls` give the same values on every city
except Presheva (scores 0.8395, 0.8596 and 0.9011, costs within 3 euro). The
table shows `dp-memo`.

| City | Score | Cost (euro) | CO2 (kg) | Imbalance (s) |
|---|---:|---:|---:|---:|
| Johannesburg | 1.0000 | 124,306 | 57,268 | 345,105 |
| Ljubljana | 1.0000 | 18,326 | 7,942 | 111,477 |
| New-York | 1.0000 | 104,131 | 46,705 | 306,069 |
| Presheva | 0.8596 | 732 | 217 | 5 |
| Prishtina | 1.0000 | 5,482 | 2,203 | 42,423 |
| Shkupi | 1.0000 | 10,311 | 4,397 | 64,951 |
| Sydney | 1.0000 | 215,767 | 98,754 | 480,464 |
| Tirana | 1.0000 | 9,085 | 3,723 | 74,930 |
| Ulqini | 0.7889 | 4,167 | 1,631 | 1,296 |
| Vienna | 1.0000 | 34,584 | 15,115 | 146,317 |

## Extended instances: constraints and combined score

Violations are counted per cleaning step (time window, tank) or per traversal
(compatibility). Preference and noise are objective scores (1 is best). The
combined score uses all nine objectives with the weights of the instance
file; the final score is the combined score, or 0 when a hard constraint is
violated. `dp-memo-ls` equals `dp-memo` and `preprocessing` equals `greedy`
everywhere except hardened instance_E and realistic Presheva; they are left
out.

| Dataset | Instance | Algorithm | Original | Combined | Time window | Compatibility | Tank | Preference | Noise | Final |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| hardened | instance_A | dp-memo | 0.4911 | 0.5612 | 0 | 0 | 0 | 0.809 | 1.000 | 0.5612 |
| hardened | instance_A | greedy | 0.4639 | 0.5132 | 0 | 0 | 0 | 0.886 | 1.000 | 0.5132 |
| hardened | instance_B | dp-memo | 0.4223 | 0.4585 | 0 | 2 | 5 | 0.353 | 0.222 | 0 |
| hardened | instance_B | greedy | 0.3873 | 0.4707 | 1 | 1 | 8 | 0.251 | 0.222 | 0 |
| hardened | instance_C | dp-memo | 0.4287 | 0.4515 | 6 | 1 | 45 | 0.426 | 0.363 | 0 |
| hardened | instance_C | greedy | 0.3607 | 0.4750 | 6 | 1 | 52 | 0.271 | 0.652 | 0 |
| hardened | instance_D | dp-simple | 0.4598 | 0.4993 | 9 | 15 | 129 | 0.402 | 0.726 | 0 |
| hardened | instance_D | dp-memo | 0.4598 | 0.4427 | 9 | 13 | 148 | 0.406 | 0.796 | 0 |
| hardened | instance_D | greedy | 0.4002 | 0.5075 | 7 | 8 | 126 | 0.383 | 0.866 | 0 |
| hardened | instance_E | dp-memo | 0.4381 | 0.4662 | 32 | 27 | 274 | 0.363 | 0.642 | 0 |
| hardened | instance_E | greedy | 0.3741 | 0.4149 | 29 | 16 | 276 | 0.359 | 0.607 | 0 |
| hardened | Presheva | dp-memo | 0.4791 | 0.5057 | 52 | 0 | 0 | 0.416 | 0.509 | 0 |
| hardened | Presheva | greedy | 0.4340 | 0.5591 | 50 | 0 | 0 | 0.436 | 0.706 | 0 |
| hardened | Prishtina | dp-memo | 0.4819 | 0.5991 | 421 | 0 | 0 | 0.448 | 0.724 | 0 |
| hardened | Prishtina | greedy | 0.4348 | 0.6241 | 480 | 0 | 0 | 0.462 | 0.754 | 0 |
| hardened | Ulqini | dp-memo | 0.4844 | 0.5307 | 227 | 0 | 0 | 0.435 | 0.587 | 0 |
| hardened | Ulqini | greedy | 0.4377 | 0.5079 | 225 | 0 | 0 | 0.464 | 0.553 | 0 |
| realistic | Presheva | dp-simple | 0.8395 | 0.5876 | 36 | 33 | 0 | 0.370 | 0.728 | 0 |
| realistic | Presheva | dp-memo | 0.8596 | 0.5972 | 39 | 19 | 0 | 0.415 | 0.627 | 0 |
| realistic | Presheva | dp-memo-ls | 0.9011 | 0.6387 | 42 | 21 | 0 | 0.492 | 0.688 | 0 |
| realistic | Prishtina | dp-memo | 1.0000 | 0.6639 | 566 | 0 | 0 | 0.569 | 0.578 | 0 |
| realistic | Ulqini | dp-memo | 0.7889 | 0.5557 | 197 | 0 | 0 | 0.352 | 0.820 | 0 |

## Observations

* **A higher original score does not mean a cheaper or cleaner plan.** On
  every instance A–E greedy has the lowest score but also the lowest cost and
  CO2: its trucks work fewer hours in total.
* **Equal scores can hide large differences.** On instance_D, `dp-simple` and
  `dp-memo` both score 0.4598, but `dp-memo` costs 15% less (27,361 vs 32,369
  euro) while its workload imbalance is almost 9 times larger (216,119 vs
  24,353 s).
* **On the cities DP is better on score, cost and CO2 at once**, but on every
  hardened city its imbalance is within 0.4% of T: at least one truck (almost)
  stays at the depot while another works the whole shift. This is the trade-off between the cost and
  balance objectives described in `docs/extended/objectives.md`.
* **Only 5 of the 49 solutions on extended instances satisfy every hard
  constraint**, all of them on instance_A. The existing algorithms do not
  know the new constraints, so this is expected; it shows that the
  constraints are active and that the test instances need a new algorithm.
* **Time windows are violated on every other instance.** Tank violations
  appear only on the synthetic instances B–E, never on the city instances.
  Narrow streets exist only on B–E and realistic Presheva, so compatibility
  is violated only there.
* **The extended weights change the ranking.** With the combined score of the
  extended instances, greedy is ahead of every DP variant on instance_C,
  instance_D, Presheva and Prishtina (hardened), although its original score
  is lower on all of them. Its delay and noise scores are higher than those
  of dp-memo on all four (it finishes due streets earlier and cleans fewer
  sensitive streets in the quiet hours), and on C and D it is also cheaper.
* **Preferred times are met poorly by every algorithm.** Apart from
  instance_A, the preference score is between 0.25 and 0.57: none of the
  algorithms knows the preferred times, and without waiting a route can only
  move a cleaning by changing its order.

Raw data (one line per solution, all objectives and scores): `hardened.csv`,
`realistic.csv`.
