# Extended Street Cleaning Problem: Specification

This document extends the instance and the specification of the CLIPP street
cleaning problem. It defines the extended problem, adds seven objectives to
the two of the original score and three hard constraints, defines their
parameters and data format, and provides a set of test instances. It does not
add a new algorithm: the saved solutions of the existing algorithms are
evaluated against the extended model.

| Part | Details | Code | Tests |
|---|---|---|---|
| Objectives | [extended/objectives.md](extended/objectives.md) | `clipp/extended/objectives.py` | `tests/test_extended_objectives.py` |
| Constraints | [extended/constraints.md](extended/constraints.md) | `clipp/extended/simulate.py`, `clipp/extended/constraints.py` | `tests/test_extended_constraints.py` |
| Data format and test instances | [extended/data-format.md](extended/data-format.md) | `clipp/extended/model.py`, `clipp/extended/instance_check.py`, `scripts/make_extended_instances.py` | `tests/test_extended_instances.py` |
| Evaluation of saved solutions | [results](../data/output/extended_evaluation/README.md) | `scripts/evaluate_extended.py` | `tests/test_extended_objectives.py` |

## Problem definition

### Context

A city cleans its streets with a fleet of sweeper trucks during one shift.
The original CLIPP problem asks which streets each truck should clean and in
which order, so that every mandatory street is cleaned, as much of the
optional streets as possible is cleaned, and little water is wasted. It
ignores what the city also has to answer for in practice: how much the shift
costs, how much CO2 it emits, whether important streets are cleaned first
and on time, whether the drivers' shifts are fair, and whether the cleaning
disturbs residents or blocks streets at the wrong time. It also assumes that
water is unlimited, that every truck fits every street and that a street can
be cleaned at any time.

The extended problem keeps the original problem as it is and adds these
aspects as measurable objectives and as constraints, with parameters that
each instance can set.

### Input

An instance consists of the original `.txt` file and an optional
`<name>.ext.json` file with the new parameters
([data format](extended/data-format.md)).

| Element | Symbol | From | Meaning |
|---|---|---|---|
| Junctions | N, depot c | `.txt` | nodes of a directed graph; every route starts and ends at the depot |
| Streets | j ∈ 1..M | `.txt` | directed edges with traversal time t_j (s), length L_j (m), category and required capacity r_j |
| Street category | M / O / C | `.txt` | mandatory (must be cleaned), optional (cleaning earns score), connector (driven only) |
| Fleet | k ∈ K | `.txt` | vehicles of type S, M or L with capacity 10, 20 or 30 L/km |
| Shift length | T | `.txt` | every route must end at the depot within T seconds |
| Weight of coverage | α | `.txt` | weight of Coverage against Efficiency in the original score |
| Vehicle costs | F_k, c_k | `.ext.json` | fixed cost per shift (euro) and cost per hour (euro/h) of each type |
| Vehicle emissions | e_k^clean, e_k^move | `.ext.json` | kg CO2 per hour while cleaning and while only driving |
| Tank | W_k | `.ext.json` | water tank size of each type (L) |
| Truck width | w_k | `.ext.json` | narrowest street a type can drive on (m) |
| Refill points | R | `.ext.json` | junctions where the tank is refilled (hydrants, the depot) |
| Quiet hours | [q_1, q_2] | `.ext.json` | period of the shift in which sensitive streets should not be cleaned |
| Street priority | p_j | `.ext.json` | 1 normal, 2 important, 3 critical (main road, hospital access) |
| Due time | d_j | `.ext.json` | the street should be clean by this time |
| Time window | [e_j, l_j] | `.ext.json` | the street may only be cleaned inside this interval |
| Street width | b_j | `.ext.json` | width of the street (m) |
| Preferred time | π_j | `.ext.json` | preferred start of cleaning (s) |
| Noise sensitivity | n_j | `.ext.json` | the street is in a sensitive zone (hospital, school, homes) |
| Weights | w_i | `.ext.json` | importance of each objective in the combined score |

Every parameter of the `.ext.json` file is optional. Without the file the
instance is the original problem.

### Decisions

A solution gives, for every vehicle k, a closed route from the depot (a
sequence of junctions and the streets driven) and the set of streets that k
cleans on it. This is the solution format of the original problem; it is not
changed, so every existing solver produces valid input for the extended
model.

### Timing and water

The solution format has no times. Times and water levels are derived by
replaying each route:

1. Every vehicle leaves the depot at time 0 with a full tank.
2. A vehicle enters each street at the current time s and leaves it at
   s + t_j. It never waits.
3. A street that the vehicle cleans is cleaned on its first traversal by that
   vehicle. When several vehicles clean the same street, the earliest
   cleaning counts for the objectives.
4. Cleaning street j uses the vehicle's rate (10, 20 or 30 L/km) times L_j.
   At a refill point the tank is filled completely, without loss of time.

This gives the start s_j and end a_j of every cleaning and the water left
before each one, which the objectives and the constraints use.

### Constraints

A solution is feasible only if it satisfies every hard constraint. There are
no soft constraints: wishes that may be traded off against other goals are
objectives.

| # | Constraint | Origin | Rule |
|---|---|---|---|
| 1 | Mandatory streets | original | every M street is cleaned by some vehicle |
| 2 | Capacity | original | vehicle k cleans j only if its capacity ≥ r_j |
| 3 | Shift length | original | every route is a closed walk from the depot that ends within T |
| 4 | Time windows | new | every cleaning of j starts at or after e_j and ends at or before l_j |
| 5 | Vehicle–street compatibility | new | vehicle k never drives on a street with b_j < w_k |
| 6 | Tank with refill points | new | a vehicle never starts a cleaning with less water than it needs |

Constraints 1–3 are checked by the original validator (`clipp/validator.py`),
4–6 by [extended/constraints.md](extended/constraints.md). A violation of 4–6
is counted, so the evaluation also shows how far an infeasible solution is
from feasibility.

### Objectives

Every objective is measured in its own unit and turned into a score in
[0, 1], where 1 is best, by comparing it with the worst case on the same
instance. Details, parameters and a worked example:
[extended/objectives.md](extended/objectives.md).

| # | Objective | Goal | Measured as | Score |
|---|---|---|---|---|
| – | Coverage | maximize | cleaned share of the length of the M and O streets (original) | as in CLIPP |
| – | Efficiency | maximize | water not wasted (original) | as in CLIPP |
| 1 | Operational cost | minimize | C = Σ (F_k + c_k · t_k / 3600) over vehicles that leave the depot (euro) | 1 − C / C_max, C_max: every vehicle works T |
| 2 | CO2 emissions | minimize | E = Σ (e_k^clean · cleaning time + e_k^move · driving time) / 3600 (kg) | 1 − E / E_max, E_max: every vehicle at its higher rate for T |
| 3 | Priority coverage | maximize | Σ p_j L_j of the cleaned streets over Σ p_j L_j of all M and O streets | the share itself |
| 4 | Workload balance | minimize the imbalance | B = max_k t_k − min_k t_k over the whole fleet (s) | 1 − B / T |
| 5 | Service delay | minimize | D = Σ max(0, a_j − d_j) over streets with a due time (s) | 1 − D / D_max, D_max: every such street ends at T |
| 6 | Preferred cleaning times | minimize the deviation | Σ min(\|s_j − π_j\|, m_j) over streets with a preferred time (s), m_j = max(π_j, T − π_j) | 1 − deviation / Σ m_j |
| 7 | Noise in quiet hours | minimize | seconds of cleaning on sensitive streets inside [q_1, q_2] | 1 − quiet-hour time / cleaning time of all sensitive streets |

A street that should be cleaned but is not counts as the worst case in
objectives 3, 5 and 6 (no priority credit, finished at T, largest deviation),
so leaving a street out never improves them.

Objectives 6 and 7 were first modelled as soft constraints with a penalty.
They describe wishes, not rules that make a plan impossible, and they are
measured and traded off exactly like the other objectives, so they are
objectives with their own weight.

### Combined and final score

$$S = \frac{\sum_i w_i\, s_i}{\sum_i w_i} \qquad
i \in \{coverage, efficiency, cost, co2, priority, balance, delay, preference, noise\}$$

$$S_{final} = \begin{cases} S & \text{all hard constraints hold} \\ 0 & \text{otherwise} \end{cases}$$

Without `objective_weights`, w_coverage = α, w_efficiency = 1 − α and all
other weights are 0, so S equals the original CLIPP score. The test
instances use coverage 0.2, efficiency 0.1, cost 0.1, CO2 0.1, priority 0.15,
balance 0.1, delay 0.1, preference 0.05 and noise 0.1.

### Assumptions and limitations

| # | Limitation | Consequence |
|---|---|---|
| L1 | The parameter values (costs, emission rates, priorities, due times, windows, widths, tank sizes, quiet hours) are synthetic, drawn within plausible ranges; they are not data of the cities. | Euro and kg values are estimates for comparing solutions, not forecasts of real costs. |
| L2 | The solution format has no times and no waiting. | Times come from the replay. A vehicle can only reach a street later by driving a detour, so time windows, due times, preferred times and quiet hours are met only through the order of the route. |
| L3 | The format does not say on which traversal a street is cleaned. | A cleaned street is assumed to be cleaned on its first traversal by that vehicle. |
| L4 | One shift: all vehicles start at time 0 at the depot, travel times are fixed (no traffic), and the quiet hours are one interval of the shift. | Night and day shifts, traffic and several quiet periods are not modelled. |
| L5 | Refilling takes no time and the tank starts full. | The tank constraint is a lower bound on the real difficulty. |
| L6 | Connector streets have length 0 in the instance format. | Cost and CO2 are computed from time, not distance; otherwise driving on connectors would cost and emit nothing. |
| L7 | Scores are relative to a worst case of the same instance, and the weights are a policy choice. | A score compares solutions of one instance, not different cities. A score of 1 is usually not reachable (no plan has zero cost). A weighted sum cannot show the whole trade-off, for example between cost and balance. |
| L8 | No algorithm optimizes the extended model; the saved solutions ignore it. | The evaluation measures how far existing solutions are from the extended goals, not the best achievable values. |
| L9 | Eleven test instances: the hardened synthetic A–E and three small cities (hardened and realistic), the ones with saved solutions. | Results on larger cities are not shown; the generator can create them. |

### How the limitations shape the objectives

Each objective is stated so that it can be measured exactly with the data
the model has, and only claims what that data supports.

| Objective | Specific and measurable because | Realistic within the limitations because |
|---|---|---|
| Cost | computed from route times and two parameters per vehicle type | time-based (L6); idle vehicles cost nothing; values are estimates (L1), so only differences between solutions are interpreted |
| CO2 | computed from cleaning and driving time per vehicle | time-based (L6) with separate rates for cleaning and driving; rates are estimates (L1) |
| Priority coverage | weighted cleaned length, equal to Coverage when all p_j = 1 | uses only the cleaning decision, which the format contains exactly (no timing assumption) |
| Workload balance | difference of work times in seconds | work time is exact from the replay; counts idle vehicles, which conflicts with cost on purpose (L7) |
| Service delay | seconds late per street with a due time | uses the replayed end times (L2, L3); since vehicles cannot wait, lateness is the only timing goal that existing solutions can improve by reordering |
| Preferred times | seconds of deviation, capped at m_j | a wish, not a rule, because without waiting (L2) an exact time often cannot be met; therefore an objective, not a constraint |
| Noise | seconds of sensitive cleaning in quiet hours | one quiet interval per shift (L4); a wish that the city can trade against cost or coverage, therefore an objective |

### Goals of this work

| Goal | Measure of success | Status |
|---|---|---|
| G1. Define the extended problem with formulas and parameters | every objective and constraint has a formula, units, defaults and a hand-computed example | done: this document and `docs/extended/` |
| G2. Keep the original problem as a special case | with default parameters, combined score = original score on all 105 saved solutions | done: equal on all 105 |
| G3. Provide checked test instances | 11 `.ext.json` files, reproducible from seed 2026, passing the instance checks | done |
| G4. Evaluate the existing algorithms on the extended model | all 105 saved solutions evaluated; violations and scores reported per solution | done: `data/output/extended_evaluation/` |
| G5. Verify the implementation | unit tests with hand-computed values | done: 29 tests pass |

Out of scope, because of L1 and L8: a new algorithm for the extended model,
real cost and emission data, and the best achievable value of each
objective.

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
objective_weights: coverage, efficiency, cost, co2, priority, balance, delay,
                   preference, noise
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
| Ranking | with the extended weights greedy is ahead of every DP variant on 4 of the 8 hardened instances, although its original score is lower |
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
| Objectives of a solution | O(R + M + K) | O(R + M + K) |
| Constraints of a solution | O(R + M) | O(R + M) |
| Checking an instance file | O(V · (N + M) log N), two Dijkstra runs per vehicle type (V ≤ 3) | O(N + M) |

R is the total number of street traversals in the solution.
