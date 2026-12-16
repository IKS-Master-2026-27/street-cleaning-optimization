# Extended Street Cleaning Problem: Specification

This document extends the instance and the specification of the CLIPP street
cleaning problem. It adds five objective variants and five constraints,
defines their parameters and data format, and provides a set of test
instances. It does not add a new algorithm: the saved solutions of the
existing algorithms are evaluated against the extended model.

| Part | Details | Code | Tests |
|---|---|---|---|
| Objective variants | [extended/objectives.md](extended/objectives.md) | `clipp/extended/objectives.py` | `tests/test_extended_objectives.py` |
| Constraints | [extended/constraints.md](extended/constraints.md) | `clipp/extended/simulate.py`, `clipp/extended/constraints.py` | `tests/test_extended_constraints.py` |
| Data format and test instances | [extended/data-format.md](extended/data-format.md) | `clipp/extended/model.py`, `clipp/extended/instance_check.py`, `scripts/make_extended_instances.py` | `tests/test_extended_instances.py` |
| Evaluation of saved solutions | [results](../data/output/extended_evaluation/README.md) | `scripts/evaluate_extended.py` | `tests/test_extended_objectives.py` |

## Original problem

A city is a directed graph of N junctions and M streets. Every street j has a
traversal time t_j, a length L_j, a category (M mandatory, O optional,
C connector) and a required capacity. K vehicles of type S, M or L (capacity
10, 20, 30 L/km) start and end at the depot C and each route must take at most
T seconds. A vehicle can clean a street only if its capacity is at least the
street's requirement. The score is

$$S = \alpha \cdot \text{Coverage} + (1 - \alpha) \cdot \text{Efficiency}$$

with Coverage the cleaned share of the length of the M and O streets and
Efficiency the cleaned length per total route time, normalised.

## What the extension adds

### Objective variants

| # | Objective | Direction | Main parameters |
|---|---|---|---|
| 1 | Operational cost | minimize | fixed cost and cost per hour of each vehicle type |
| 2 | CO2 emissions | minimize | emission per hour while cleaning and while driving |
| 3 | Coverage of priority streets | maximize | priority of each street |
| 4 | Vehicle workload balance | minimize the imbalance | (route times only) |
| 5 | Service delay | minimize | due time of each street |

Each objective is turned into a score in [0, 1] (1 is best). The combined
score is a weighted mean of coverage, efficiency and the five scores, with
weights from the instance file. With the default weights (α for coverage,
1 − α for efficiency, 0 for the rest) it equals the original score.

### Constraints

| # | Constraint | Type | Main parameters |
|---|---|---|---|
| 1 | Time windows per street | hard | `time_window` of a street |
| 2 | Vehicle–street compatibility | hard | street `width`, vehicle `min_street_width` |
| 3 | Tank capacity with refill points | hard | vehicle `tank_liters`, `refill_nodes` |
| 4 | Preferred cleaning times | soft | street `preferred_time` |
| 5 | Noise in sensitive zones | soft | `quiet_hours`, street `noise_sensitive` |

A hard constraint makes a solution infeasible. A soft constraint gives a
penalty in [0, 1]. The final score is

$$S_{final} = \begin{cases} \max(0,\ S_{combined} - w_{pref} P_{pref} - w_{noise} P_{noise}) & \text{no hard violation} \\ 0 & \text{otherwise} \end{cases}$$

### Timing rule

The solution format has no times and no waiting. A route is replayed from
time 0 at the depot, street by street; a listed cleaned street is cleaned on
its first traversal by that vehicle. This gives the start and end of every
cleaning, which the time windows, delays, preferences and noise use.

## Data format

The `.txt` instance and the solution format are unchanged, so every existing
solver and the validator still work. The new parameters are stored next to
the instance in `data/input/extended_instances/<dataset>/<name>.ext.json`:

```text
base_instance, seed
vehicle_types.<S|M|L>: fixed_cost, cost_per_hour, co2_clean_kg_per_hour,
                       co2_move_kg_per_hour, tank_liters, min_street_width
refill_nodes, quiet_hours
streets.<id>: priority, due_time, time_window, width, preferred_time, noise_sensitive
objective_weights: coverage, efficiency, cost, co2, priority, balance, delay
penalty_weights: preference, noise
```

Every key is optional. The full table with units, ranges and defaults is in
[extended/data-format.md](extended/data-format.md).

## Test instances

Eleven instances, generated with a fixed seed from the hardened (synthetic
A–E and three cities) and realistic (three cities) datasets. Each file is
checked against its instance: every refill node can be reached, every time
window can be met and every mandatory street can still be cleaned by some
vehicle type of the fleet.

```powershell
python scripts/make_extended_instances.py               # generate and check
python scripts/make_extended_instances.py --check-only  # check the saved files
```

## Evaluation of existing solutions

```powershell
python scripts/evaluate_extended.py --cities                  # hardened
python scripts/evaluate_extended.py --dataset realistic
python scripts/evaluate_extended.py --cities --default-parameters
```

All 105 saved solutions of the hardened and realistic datasets are valid.
With the default parameters their combined score equals the original score,
so the extension keeps the original objective. On the eleven extended
instances (49 solutions):

| Finding | Details |
|---|---|
| Hard constraints | only 5 of 49 solutions are feasible, all on instance_A |
| Time windows | violated on every extended instance except instance_A |
| Tank | violated only on the synthetic instances B–E |
| Compatibility | violated on B–E and realistic Presheva (the only instances with narrow streets) |
| Ranking | with the extended weights greedy is ahead of every DP variant on 5 of the 8 hardened instances, although its original score is lower |
| Equal scores | on instance_D dp-simple and dp-memo have the same original score, but dp-memo is 15% cheaper and its workload imbalance is about 9 times larger |

The existing algorithms do not know the new constraints, so the violations
are expected: they show that the constraints are active and that the
extended instances need a new algorithm. Tables and the full data are in
[data/output/extended_evaluation/](../data/output/extended_evaluation/README.md).

## Tests

```powershell
python -m unittest tests.test_extended_objectives tests.test_extended_constraints tests.test_extended_instances
```

The objective and constraint tests use the example of the CLIPP problem
definition and values computed by hand. The instance tests check the format,
the feasibility checks and that the generator is repeatable for a seed.

## Complexity

| Step | Time | Memory |
|---|---|---|
| Objectives of a solution | O(R + M + K) | O(M + K) |
| Constraints of a solution | O(R + M) | O(R + M) |
| Checking an instance file | O(V · (N + M) log N), two Dijkstra runs per vehicle type (V ≤ 3) | O(N + M) |

R is the total number of street traversals in the solution.

## Limitations

* The parameter values are synthetic, drawn at random within plausible
  ranges; they are not real data of the cities.
* No algorithm in the repository optimises the new objectives or respects the
  new constraints, so the evaluation shows how far the existing solutions are
  from them, not what is achievable.
* The solution format has no waiting, so a vehicle can only arrive later at a
  street by driving a detour.
* Refilling takes no time.
