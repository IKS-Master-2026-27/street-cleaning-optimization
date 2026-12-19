# Extended Data Format and Test Instances

The original instance file (`.txt`) is not changed, so every existing solver
still reads it. The new parameters of the extended problem are stored next
to it in `<name>.ext.json`. Every key is optional; a missing value takes the
default of the module that uses it.

Code: `clipp/extended/model.py` (read and check the format),
`clipp/extended/instance_check.py` (check against the instance),
`scripts/make_extended_instances.py` (generate the test instances).
Tests: `tests/test_extended_instances.py`.

```powershell
python scripts/make_extended_instances.py               # generate and check the test set
python scripts/make_extended_instances.py --check-only  # check the saved files
python -m unittest tests.test_extended_instances
```

## Example

```json
{
 "base_instance": "data/input/hardened_instances/synthetic/instance_A.txt",
 "seed": 2026,
 "vehicle_types": {
  "S": {"fixed_cost": 50, "cost_per_hour": 35, "co2_clean_kg_per_hour": 19,
        "co2_move_kg_per_hour": 13, "tank_liters": 600, "min_street_width": 2.5},
  "M": {"...": "..."},
  "L": {"...": "..."}
 },
 "refill_nodes": [0, 7],
 "quiet_hours": [15736, 36716],
 "streets": {
  "8": {"priority": 3, "due_time": 18000, "time_window": [0, 24000], "width": 3.1,
        "preferred_time": 9000, "noise_sensitive": true}
 },
 "objective_weights": {"coverage": 0.2, "efficiency": 0.1, "cost": 0.1, "co2": 0.1,
                       "priority": 0.15, "balance": 0.1, "delay": 0.1,
                       "preference": 0.05, "noise": 0.1}
}
```

All times are seconds from the start of the shift, on the same clock as the
time limit T. Street keys are the street indices of the `.txt` file (the
order of the street lines, from 0), written as JSON strings.

## Fields

| Field | Type | Unit | Range | Default | Used by |
|---|---|---|---|---|---|
| `base_instance` | text | | path of the `.txt` file | | reference |
| `seed` | integer | | | | reference |
| `vehicle_types.<S/M/L>.fixed_cost` | number | euro per shift | ≥ 0 | 50 / 70 / 90 | cost objective |
| `vehicle_types.<S/M/L>.cost_per_hour` | number | euro per hour | ≥ 0 | 35 / 45 / 60 | cost objective |
| `vehicle_types.<S/M/L>.co2_clean_kg_per_hour` | number | kg CO2 per hour | ≥ 0 | 19 / 27 / 38 | CO2 objective |
| `vehicle_types.<S/M/L>.co2_move_kg_per_hour` | number | kg CO2 per hour | ≥ 0 | 13 / 19 / 27 | CO2 objective |
| `vehicle_types.<S/M/L>.tank_liters` | number | litres | ≥ 0 | unlimited | tank constraint |
| `vehicle_types.<S/M/L>.min_street_width` | number | metres | ≥ 0 | 0 | compatibility constraint |
| `refill_nodes` | list of junctions | | 0 ≤ j < N | none | tank constraint |
| `quiet_hours` | [start, end] | s | 0 ≤ start < end ≤ T | none | noise objective |
| `streets.<j>.priority` | number | | ≥ 0 (1, 2 or 3) | 1 | priority objective |
| `streets.<j>.due_time` | number | s | 0 ≤ d ≤ T | none | delay objective |
| `streets.<j>.time_window` | [start, end] | s | 0 ≤ start < end | none | time-window constraint |
| `streets.<j>.width` | number | metres | > 0 | unlimited | compatibility constraint |
| `streets.<j>.preferred_time` | number | s | 0 ≤ p ≤ T | none | preference objective |
| `streets.<j>.noise_sensitive` | true / false | | | false | noise objective |
| `objective_weights.<name>` | number | | ≥ 0 | α and 1 − α | combined score |

The objective names are coverage, efficiency, cost, co2, priority, balance,
delay, preference and noise. An earlier version had a separate
`penalty_weights` key for preference and noise; it is rejected with a message
to move these weights to `objective_weights`.

`model.py` rejects unknown keys, values of the wrong type, negative numbers
and intervals whose start is not before their end. It reports every error at
once, so a file can be fixed in one pass.

## Checks against the instance

`check_extended_instance(instance, parameters)` returns every problem found.
It checks that:

1. every refill node exists and can be reached from the depot and left again
   within T;
2. quiet hours, due times and preferred times are not after T;
3. every street with parameters exists, and connector streets have no time
   window;
4. every time window can be met: some vehicle can arrive, clean the street
   inside the window and still return to the depot by T;
5. every mandatory street can still be cleaned by at least one vehicle type of
   the fleet: enough capacity, the street is wide enough, the tank holds the
   water for the whole street, and the street can be reached and left in time
   using only streets wide enough for that vehicle type.

These are necessary conditions. Passing them does not prove that a solution
satisfying every constraint at once exists.

## Test instances

`data/input/extended_instances/<dataset>/<name>.ext.json`, generated with seed
2026:

| Dataset | Instances | Base files |
|---|---|---|
| `hardened` | instance_A … instance_E, Presheva, Prishtina, Ulqini | `data/input/hardened_instances/` |
| `realistic` | Presheva, Prishtina, Ulqini | `data/input/realistic_instances/` |

The base instances are the hardened and realistic datasets, because they have
valid saved solutions of the other algorithms. `data/input/syntetic_generated/`
is not used: its time limits changed in commit 6949c15, and the saved
solutions no longer fit them. The three smallest cities keep the files small
(at most 240 KB); the generator can produce the other cities with
`--names`.

How the values are drawn, for the mandatory and optional streets:

| Attribute | Share of streets | Value |
|---|---|---|
| priority 3 / priority 2 | 10% / 20% | |
| `due_time` | 15% | earliest possible end of cleaning × 1.5–3, at most T |
| `time_window` | 8% | 60%: [0, earliest end × 2–4] (clean before); 40%: [0.3–0.6 · T, T] (clean after); kept only if it can be met |
| `preferred_time` | 10% | 0–0.9 · T |
| `noise_sensitive` | 5% | true |
| `width` (optional streets only) | 10% | 2.5–3.4 m |

Every instance also gets the depot and 2% of its junctions (at most 50) as
refill nodes, quiet hours from 0.3 · T to 0.7 · T, the vehicle parameters
above and fixed objective weights (coverage 0.2, efficiency 0.1, cost 0.1,
CO2 0.1, priority 0.15, balance 0.1, delay 0.1, preference 0.05, noise 0.1).

Each file is checked after it is generated. If narrow streets cut off a
mandatory street for every vehicle type that could clean it, the generator
halves the share of narrow streets and tries again, and finally leaves them
out. On the city instances this happens every time: the street networks have
many dead ends and one-way streets, so even a few narrow optional streets
block the large trucks. Narrow streets therefore appear only on the
synthetic instances B–E and on the realistic Presheva instance.

## Limitations

* The values are synthetic: they are drawn at random within plausible ranges,
  not taken from real city data.
* Widths are only given to optional streets, so a mandatory street is never
  narrow by itself.
* The checks are necessary conditions, not a proof that a feasible solution
  exists.
