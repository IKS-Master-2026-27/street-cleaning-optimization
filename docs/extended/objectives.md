# Objective Function Variants

The original CLIPP score combines two objectives: Coverage (cleaned length)
and Efficiency (water not wasted). This extension adds seven more, each
normalized to a score in [0, 1] where 1 is best, so that all nine can be
compared and combined in the same way. Objectives 6 and 7 (preferred
cleaning times and noise in quiet hours) are wishes that can be traded off
against the others, so they are objectives and not constraints. The
limitations L1–L9 referred to below are listed in the
[problem definition](../extended-problem-specification.md#assumptions-and-limitations).

Code: `clipp/extended/objectives.py`. Tests: `tests/test_extended_objectives.py`.

```powershell
python -m unittest tests.test_extended_objectives
python scripts/evaluate_extended.py --cities
```

## Notation

| Symbol | Meaning |
|---|---|
| K | vehicles of the fleet, k ∈ K |
| T | time limit of every vehicle (s), from the instance header |
| t_k | work time of vehicle k: sum of the traversal times of its route (s) |
| t_k^clean, t_k^move | part of t_k spent cleaning / driving without cleaning |
| J | mandatory and optional streets; L_j their length (m) |
| s_j, a_j | time at which the cleaning of street j starts / ends (earliest over all vehicles) |

Timing follows the saved solution format, which has no waiting: every vehicle
starts at time 0 and the clock advances by the traversal time of each
street. A listed cleaned street is cleaned on its first traversal by that
vehicle, the same rule as the route report (`clipp/route_report.py`).

## 1. Operational cost (minimize)

A vehicle that leaves the depot costs a fixed amount per shift (driver,
preparation) plus an hourly rate while it works.

$$C = \sum_{k:\,t_k>0} \left(F_k + c_k \frac{t_k}{3600}\right) \qquad
C_{max} = \sum_{k} \left(F_k + c_k \frac{T}{3600}\right) \qquad
s_{cost} = 1 - \frac{C}{C_{max}}$$

C_max is the cost when every vehicle works the whole shift.

| Parameter | Unit | Default S / M / L |
|---|---|---|
| `fixed_cost` (F_k) | euro per shift | 50 / 70 / 90 |
| `cost_per_hour` (c_k) | euro per hour | 35 / 45 / 60 |

Cost is computed from time because connector streets have length 0 (L6). The
default rates are estimates (L1): only differences between solutions of the
same instance are meaningful.

## 2. CO2 emissions (minimize)

Cleaning (brushes, water pump) burns more fuel per hour than driving alone.
Time is used instead of distance because connector streets have length 0 in
the instance format, so driving on them would otherwise emit nothing.

$$E = \sum_{k} \frac{e_k^{clean}\, t_k^{clean} + e_k^{move}\, t_k^{move}}{3600} \qquad
E_{max} = \sum_{k} \max(e_k^{clean}, e_k^{move}) \frac{T}{3600} \qquad
s_{co2} = 1 - \frac{E}{E_{max}}$$

| Parameter | Unit | Default S / M / L |
|---|---|---|
| `co2_clean_kg_per_hour` (e^clean) | kg CO2 per hour | 19 / 27 / 38 |
| `co2_move_kg_per_hour` (e^move) | kg CO2 per hour | 13 / 19 / 27 |

The defaults assume diesel sweepers burning about 5–14 litres per hour at
2.68 kg CO2 per litre. They are estimates for comparison, not measured data.

## 3. Coverage of priority streets (maximize)

Main roads, hospital access roads and market streets matter more than quiet
side streets. Each street gets a priority p_j (1 = normal, 2 = important,
3 = critical) and the cleaned length is weighted by it.

$$s_{priority} = \frac{\sum_{j \in J,\ j \text{ cleaned}} p_j L_j}{\sum_{j \in J} p_j L_j}$$

| Parameter | Unit | Default |
|---|---|---|
| `priority` (p_j) | number ≥ 0 | 1 |

With all priorities equal to 1 this is exactly the original Coverage.

## 4. Vehicle workload balance (minimize the imbalance)

Drivers should have similar shifts: one working 8 hours while another works
1 hour is unfair and makes overtime more likely.

$$B = \max_k t_k - \min_k t_k \qquad s_{balance} = 1 - \frac{B}{T}$$

All vehicles of the fleet count, including idle ones (t_k = 0). This
objective therefore conflicts with the cost objective, which prefers to
leave vehicles at the depot.

No new parameter.

## 5. Service delay (minimize)

Some streets should be clean by a given time, for example before a market
opens or before morning traffic. Delay is how late the cleaning ends after
that due time.

$$D = \sum_{j \in J_d} \max(0,\ a_j - d_j) \qquad
D_{max} = \sum_{j \in J_d} (T - d_j) \qquad
s_{delay} = 1 - \frac{D}{D_{max}}$$

J_d are the streets with a due time. A street with a due time that is not
cleaned counts as finished at T, the latest possible time.

| Parameter | Unit | Default |
|---|---|---|
| `due_time` (d_j) | seconds from the start of the shift, 0 ≤ d_j ≤ T | none (no delay counted) |

The end times come from the replay of the route (L2, L3).

## 6. Preferred cleaning times (minimize the deviation)

Residents or the city may prefer a street to be cleaned at a given time, for
example after the morning traffic. This is a wish, not a rule: since a
vehicle cannot wait (L2), an exact time often cannot be met, and a small
deviation is acceptable if it saves cost or keeps another street on time.

$$P = \sum_{j \in J_p} \min(|s_j - \pi_j|,\ m_j) \qquad
m_j = \max(\pi_j,\ T - \pi_j) \qquad
s_{preference} = 1 - \frac{P}{\sum_{j \in J_p} m_j}$$

J_p are the streets with a preferred time π_j, and m_j is the largest
possible deviation. A street that is not cleaned counts with m_j, so leaving
it out never improves the score.

| Parameter | Unit | Default |
|---|---|---|
| `preferred_time` (π_j) | seconds from the start of the shift, 0 ≤ π_j ≤ T | none |

## 7. Noise in quiet hours (minimize)

Streets near hospitals, schools or homes should not be cleaned during the
quiet hours, for example at night. The objective measures how much of the
cleaning on these streets falls inside the quiet hours.

$$Q = \sum_{\text{cleanings of } j \in J_n} \text{overlap}([s, s + t_j],\ [q_1, q_2]) \qquad
s_{noise} = 1 - \frac{Q}{\sum_{j \in J_n} t_j}$$

J_n are the noise-sensitive M and O streets; the sum runs over every
cleaning of such a street. Only one quiet interval per shift is modelled
(L4).

| Parameter | Unit | Default |
|---|---|---|
| `quiet_hours` ([q_1, q_2]) | seconds from the start of the shift, 0 ≤ q_1 < q_2 ≤ T | none |
| `noise_sensitive` | true / false per street | false |

## Combined score

$$S = \frac{\sum_i w_i\, s_i}{\sum_i w_i} \qquad i \in \{coverage, efficiency, cost, co2, priority, balance, delay, preference, noise\}$$

The weights are the `objective_weights` of the instance. Without them,
w_coverage = α, w_efficiency = 1 − α and all other weights are 0, so S equals
the original CLIPP score. This was checked on all 105 saved solutions of the
hardened and realistic instances: all equal. A solution that violates a hard
constraint gets the final score 0 ([constraints.md](constraints.md)).

## Parameters in the extended instance file

The objectives read these keys of `<instance>.ext.json`. Every key is
optional and falls back to its default.

```json
{
  "vehicle_types": {
    "S": {"fixed_cost": 50, "cost_per_hour": 35, "co2_clean_kg_per_hour": 19, "co2_move_kg_per_hour": 13},
    "M": {"fixed_cost": 70, "cost_per_hour": 45, "co2_clean_kg_per_hour": 27, "co2_move_kg_per_hour": 19},
    "L": {"fixed_cost": 90, "cost_per_hour": 60, "co2_clean_kg_per_hour": 38, "co2_move_kg_per_hour": 27}
  },
  "quiet_hours": [100, 200],
  "streets": {
    "8": {"priority": 3, "due_time": 100, "preferred_time": 100, "noise_sensitive": true}
  },
  "objective_weights": {"cost": 1, "co2": 1, "priority": 1, "balance": 1, "delay": 1,
                        "preference": 1, "noise": 1}
}
```

Invalid values (a negative or non-numeric value, an unknown objective name,
all weights 0, a due or preferred time after T, quiet hours outside [0, T])
are rejected with an error.

## Worked example

The example of the CLIPP problem definition: 6 junctions, 10 streets,
T = 300 s, vehicles S, M, L and its example submission. For simple
arithmetic every vehicle has `fixed_cost` 100, costs 1 euro per second and
emits 1 kg per second cleaning and 0.5 kg per second driving. Streets 6 and 8
have priority 3; streets 2, 6 and 8 have due times 100, 200 and 100. Streets 8
and 6 prefer to be cleaned at 100 and 200 s; streets 1 and 8 are
noise-sensitive and the quiet hours are [100, 200].

| Vehicle | Route | Work t_k | Cleaning | Cleaned streets (end time) |
|---|---|---|---|---|
| 1 (S) | 0 1 3 5 0 | 95 s | 70 s | 0 (30), 1 (55), 4 (70) |
| 2 (M) | 0 1 2 4 5 0 | 140 s | 35 s | 2 (65) |
| 3 (L) | 0 1 2 4 5 2 4 5 0 | 235 s | 75 s | 5 (95), 8 (160) |

| Objective | Value | Worst case | Score |
|---|---|---|---|
| Cost | 3 · 100 + 95 + 140 + 235 = 770 euro | 3 · (100 + 300) = 1200 | 0.358 |
| CO2 | 180 · 1 + 290 · 0.5 = 325 kg | 3 · 300 · 1 = 900 | 0.639 |
| Priority | 1000 + 3 · 400 = 2200 | 1000 + 3 · 350 + 3 · 400 = 3250 | 0.677 |
| Balance | 235 − 95 = 140 s | T = 300 | 0.533 |
| Delay | street 8: 60, street 2: 0, street 6 not cleaned: 100 → 160 s | 200 + 200 + 100 = 500 | 0.680 |
| Preference | street 8 starts at 115: 15; street 6 not cleaned: 200 → 215 s | 200 + 200 = 400 | 0.463 |
| Noise | street 8 cleaned 115–160: 45 s in quiet hours; street 1 (30–55): 0 | 45 + 25 = 70 s | 0.357 |

With equal weights on the first five objectives, S = 0.577; with equal
weights on all seven, S = 0.530. Without weights, S = 0.5 · 0.8 + 0.5 · 1 =
0.9, the original score of the example. These
values are checked in `tests/test_extended_objectives.py`.

## Existing solutions under the new objectives

`scripts/evaluate_extended.py` evaluates the saved solutions of the other
groups. On the hardened instances, with the default parameters:

| Instance | Algorithm | Original score | Cost score | CO2 score | Balance score |
|---|---|---|---|---|---|
| instance_E | dp_memo_ls | 0.440 | 0.008 | 0.055 | 0.988 |
| instance_E | greedy | 0.374 | 0.131 | 0.178 | 0.414 |
| Prishtina | dp_memo | 0.482 | 0.655 | 0.778 | 0.001 |
| Prishtina | greedy | 0.435 | 0.542 | 0.688 | 0.318 |

The solution with the best original score is not best on every objective. On
instance_E the DP solution keeps every truck busy almost the whole shift, so
greedy is cheaper and emits less. On Prishtina DP is cheaper, but its
workload is the least balanced. Full results: `data/output/extended_evaluation/`.

## Complexity

Let R be the total number of street traversals over all routes, M the number
of streets and K the number of vehicles. One pass over each route gives its
work time, cleaning time and the start and end of each cleaning. One pass
over the streets gives the priority, delay and preference sums, and one pass
over the cleanings the noise sum. Evaluating a solution therefore takes
`O(R + M + K)` time and `O(R + M + K)` memory, on top of the original validation
and score (`clipp/validator.py`, `clipp/scoring.py`). On the 75 hardened
solutions, reading the instance and solution files takes most of the time.

## Limitations

How each limitation of the problem definition affects the objectives:

* No waiting and no per-step cleaning flags (L2, L3): start and end times are
  sums of traversal times, and a cleaned street is cleaned on its first
  traversal by that vehicle. Delay, preference and noise use these times.
* The default costs, emission rates and street attributes are estimates (L1).
  An instance can replace them in its `.ext.json` file.
* Scores are relative to a worst case of the same instance (L7): they compare
  solutions of one instance, not cities. Balance counts idle vehicles, so it
  conflicts with cost; the weights decide which one matters more.
* The objectives only evaluate solutions; no algorithm optimizes them yet (L8).
