# New Constraints

The original problem has three hard rules: clean every mandatory street,
respect the vehicle capacity, return to the depot within T. Water is
unlimited, streets can be cleaned at any time and every vehicle fits every
street. This extension adds three hard constraints. A violation of any of
them makes a solution infeasible.

Preferred cleaning times and noise in quiet hours are not constraints. They
are wishes that can be traded off against cost or coverage, so they are
objectives 6 and 7 in [objectives.md](objectives.md). The limitations L1–L9
referred to below are listed in the
[problem definition](../extended-problem-specification.md#assumptions-and-limitations).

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

## Final score

The solution is feasible under the extended model only if it has no
violation. Its final score is the combined score of the nine objectives
([objectives.md](objectives.md)), and 0 when a hard constraint is violated:

$$S_{final} = \begin{cases} S & \text{no violation} \\ 0 & \text{otherwise} \end{cases}$$

The number of violations of each constraint is reported as well, so two
infeasible solutions can still be compared.

## Complexity

One replay visits every step of every route once, so checking a solution
takes `O(R + M)` time and `O(R + M)` memory for R traversals and M streets.

## Limitations

* No waiting (L2): a vehicle can only arrive later by driving a detour, which
  the saved solutions of the other algorithms never do on purpose.
* A street cleaned by two vehicles is checked for both cleanings.
* The tank starts full and is refilled instantly; refill time is not
  modelled (L5).
* Widths, windows and tank sizes are synthetic (L1).
