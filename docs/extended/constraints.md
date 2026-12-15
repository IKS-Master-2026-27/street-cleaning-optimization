# New Constraints

The original problem has three hard rules: clean every mandatory street,
respect the vehicle capacity, return to the depot within T. Water is
unlimited, streets can be cleaned at any time and every vehicle fits every
street. This extension adds three hard constraints and two soft ones.

* A **hard** constraint makes a solution infeasible when it is violated.
* A **soft** constraint gives a penalty in [0, 1] (0 is best) that lowers the
  score.

Code: `clipp/extended/simulate.py` (replay of a route) and
`clipp/extended/constraints.py`. Tests: `tests/test_extended_constraints.py`.
The parameters are part of `<name>.ext.json` (see `data-format.md`).

```powershell
python -m unittest tests.test_extended_constraints
```

## Timing and water

The solution format lists junctions and cleaned streets, without times and
without waiting. A route is therefore replayed step by step: the vehicle
starts at the depot at time 0, enters each street at the current time s and
leaves it at s + t_j. A listed cleaned street is cleaned on its first
traversal by that vehicle, the same rule as the route report.

Cleaning street j spends the vehicle's rate (10, 20 or 30 L/km for S, M, L)
times its length, as in the original problem. The tank starts full, and the
vehicle refills it completely whenever it is at a refill node.

## Hard 1. Time windows per street

Some streets may only be cleaned at certain times: a market street before
the market opens, a shopping street after the shops close.

| Parameter | Meaning |
|---|---|
| `streets.<j>.time_window` = [e_j, l_j] | cleaning of j must start at or after e_j and end at or before l_j (s) |

Violation: a cleaning step with s < e_j or s + t_j > l_j. A street that is not
cleaned does not violate its window (mandatory streets must be cleaned anyway).
A vehicle cannot wait, but it can take a detour to arrive later.

Example: street 8 has the window [0, 150] and is cleaned from 115 to 160 s,
so it ends 10 s too late.

## Hard 2. Vehicle–street compatibility

Large sweepers do not fit in narrow streets.

| Parameter | Meaning |
|---|---|
| `streets.<j>.width` | width of street j (m); no value means wide enough for every vehicle |
| `vehicle_types.<type>.min_street_width` | narrowest street the vehicle type can drive on (m) |

Violation: any traversal of a street, cleaning or not, by a vehicle whose
`min_street_width` is larger than the street's width. Each traversal counts.

Example: street 7 is 3.0 m wide and the L truck needs 3.5 m. The L truck
drives on street 7 twice, so there are two violations.

## Hard 3. Tank capacity with refill points

The original problem has unlimited water. Here each vehicle type has a tank,
and water is refilled only at given junctions (hydrants, the depot).

| Parameter | Meaning |
|---|---|
| `vehicle_types.<type>.tank_liters` | tank size (L); no value means unlimited |
| `refill_nodes` | junctions where the tank is filled again |

Violation: a cleaning step that needs more water than is left in the tank.

Example: the L truck has a 15 L tank and refills only at the depot. It cleans
street 5 (250 m · 30 L/km = 7.5 L) and then street 8 (400 m · 30 L/km = 12 L),
but only 7.5 L are left. With junction 4 as a refill node the tank is full
again before street 8 and there is no violation.

## Soft 1. Preferred cleaning times

Residents or the city may prefer a street to be cleaned at a given time.

| Parameter | Meaning |
|---|---|
| `streets.<j>.preferred_time` = p_j | preferred start of cleaning (s) |
| `penalty_weights.preference` | weight of the penalty in the final score |

With s_j the earliest start of cleaning of street j over all vehicles:

$$P_{pref} = \frac{\sum_j \min(|s_j - p_j|,\ m_j)}{\sum_j m_j} \qquad m_j = \max(p_j,\ T - p_j)$$

over the streets with a preferred time. m_j is the largest possible
difference. A street that is not cleaned counts with m_j, so leaving a street
out never lowers the penalty.

Example (T = 300): street 8 prefers 100 s and starts at 115 s (15 of at most
200); street 6 prefers 200 s and is not cleaned (200 of 200). P = 215 / 400.

## Soft 2. Noise limits in sensitive zones

Streets near hospitals, schools or homes should not be cleaned during quiet
hours.

| Parameter | Meaning |
|---|---|
| `quiet_hours` = [q_1, q_2] | quiet hours (s from the start of the shift) |
| `streets.<j>.noise_sensitive` | true for streets in a sensitive zone |
| `penalty_weights.noise` | weight of the penalty in the final score |

$$P_{noise} = \min\left(1,\ \frac{\sum \text{overlap}([s, s + t_j],\ [q_1, q_2])}{\sum_{j\ \text{sensitive}} t_j}\right)$$

The numerator sums, over every cleaning step on a sensitive street, the
seconds that fall inside the quiet hours. The denominator is the cleaning
time of all sensitive streets.

Example: quiet hours [100, 200]; street 8 (cleaned 115–160) and street 1
(cleaned 30–55) are sensitive. P = 45 / (45 + 25).

## Final score

The solution is feasible under the extended model only if it has no hard
violation. Its final score is the combined objective score
(`docs/extended/objectives.md`) minus the weighted penalties, and 0 when a
hard constraint is violated:

$$S_{final} = \max\left(0,\ S - w_{pref} P_{pref} - w_{noise} P_{noise}\right)$$

## Complexity

One replay visits every step of every route once, so checking a solution
takes `O(R + M)` time and `O(R + M)` memory for R traversals and M streets.

## Limitations

* No waiting: a vehicle can only arrive later by driving a detour, which the
  saved solutions of the other algorithms never do on purpose.
* A street cleaned by two vehicles is checked for both; the penalties use the
  earliest cleaning.
* The tank is refilled instantly; refill time is not modelled.
