"""Objective function variants of the extended street cleaning problem.

Every objective is turned into a score in [0, 1] where 1 is best, so the
scores can be compared and combined like Coverage and Efficiency in the
original CLIPP score. Definitions and examples: docs/extended/objectives.md.

Timing follows the saved solution format, which has no waiting: a vehicle
starts at time 0 and the clock advances by the traversal time of each street.
A listed cleaned street is cleaned on its first traversal by that vehicle
(the same rule as clipp/route_report.py).
"""

from dataclasses import dataclass
from math import isfinite

from ..parser import Instance
from ..scoring import calculate_score
from ..solver import Solution, VehicleRoute

OBJECTIVES = ("coverage", "efficiency", "cost", "co2", "priority", "balance", "delay")

# Assumed defaults, used when an instance gives no value. Costs in euro,
# emissions in kg CO2 per hour of driving (diesel sweepers of three sizes).
DEFAULT_VEHICLE_PARAMETERS = {
    "S": {"fixed_cost": 50.0, "cost_per_hour": 35.0,
          "co2_clean_kg_per_hour": 19.0, "co2_move_kg_per_hour": 13.0},
    "M": {"fixed_cost": 70.0, "cost_per_hour": 45.0,
          "co2_clean_kg_per_hour": 27.0, "co2_move_kg_per_hour": 19.0},
    "L": {"fixed_cost": 90.0, "cost_per_hour": 60.0,
          "co2_clean_kg_per_hour": 38.0, "co2_move_kg_per_hour": 27.0},
}
DEFAULT_PRIORITY = 1.0


@dataclass(frozen=True)
class RouteTimes:
    work_time: int
    cleaning_time: int
    completion: dict[int, int]  # street id -> time its cleaning ends

    @property
    def movement_time(self) -> int:
        return self.work_time - self.cleaning_time


@dataclass(frozen=True)
class ObjectiveValues:
    raw: dict[str, float]     # value in its own unit (euro, kg, seconds, ratio)
    scores: dict[str, float]  # normalized to [0, 1], 1 is best
    weights: dict[str, float]
    combined: float


def route_times(instance: Instance, route: VehicleRoute) -> RouteTimes:
    """Work time, cleaning time and the end time of each cleaning of a route."""
    streets = {street.id: street for street in instance.streets}
    remaining = set(route.cleaned_street_ids)
    clock = cleaning = 0
    completion = {}
    for street_id in route.street_ids:
        clock += streets[street_id].time
        if street_id in remaining:
            remaining.remove(street_id)
            cleaning += streets[street_id].time
            completion[street_id] = clock
    if remaining:
        raise ValueError(f"Vehicle {route.vehicle_id}: cleans untraversed streets {sorted(remaining)}")
    return RouteTimes(clock, cleaning, completion)


def _number(value, name: str, minimum: float = 0.0) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a number, got {value!r}")
    if not isfinite(value) or value < minimum:
        raise ValueError(f"{name} must be a finite number >= {minimum}, got {value!r}")
    return float(value)


def _vehicle_parameters(parameters: dict, vehicle_type: str) -> dict[str, float]:
    values = dict(DEFAULT_VEHICLE_PARAMETERS[vehicle_type])
    given = parameters.get("vehicle_types", {}).get(vehicle_type, {})
    for key in values:
        if key in given:
            values[key] = _number(given[key], f"vehicle_types.{vehicle_type}.{key}")
    return values


def _street_parameters(parameters: dict) -> dict[int, dict]:
    result = {}
    for key, values in parameters.get("streets", {}).items():
        try:
            street_id = int(key)
        except ValueError as exc:
            raise ValueError(f"streets: invalid street id {key!r}") from exc
        result[street_id] = values
    return result


def _weights(instance: Instance, parameters: dict) -> dict[str, float]:
    given = parameters.get("objective_weights")
    if given is None:
        alpha = instance.water_waste_penalty
        return {"coverage": alpha, "efficiency": 1.0 - alpha,
                "cost": 0.0, "co2": 0.0, "priority": 0.0, "balance": 0.0, "delay": 0.0}
    unknown = set(given) - set(OBJECTIVES)
    if unknown:
        raise ValueError(f"objective_weights: unknown objectives {sorted(unknown)}")
    weights = {name: _number(given.get(name, 0.0), f"objective_weights.{name}") for name in OBJECTIVES}
    if sum(weights.values()) <= 0:
        raise ValueError("objective_weights: at least one weight must be positive")
    return weights


def _ratio_score(value: float, worst: float) -> float:
    """1 - value / worst, kept in [0, 1]; a zero worst case means no cost at all."""
    if worst <= 0:
        return 1.0
    return min(1.0, max(0.0, 1.0 - value / worst))


def evaluate_objectives(instance: Instance, solution: Solution,
                        parameters: dict | None = None) -> ObjectiveValues:
    """Compute all objective variants of a valid solution.

    `parameters` is the content of an instance's .ext.json file; missing
    values take the defaults above. Without objective_weights the combined
    score equals the original CLIPP score.
    """
    parameters = parameters or {}
    base = calculate_score(instance, solution)  # raises ValueError if invalid
    horizon = instance.max_time
    times = [route_times(instance, route) for route in solution.routes]
    vehicles = [_vehicle_parameters(parameters, route.vehicle_type) for route in solution.routes]
    street_values = _street_parameters(parameters)

    # 1. Operational cost: fixed cost of each vehicle that leaves the depot
    #    plus an hourly rate for its work time. Worst case: all vehicles work T.
    cost = sum(v["fixed_cost"] + v["cost_per_hour"] * t.work_time / 3600
               for v, t in zip(vehicles, times) if t.work_time > 0)
    worst_cost = sum(v["fixed_cost"] + v["cost_per_hour"] * horizon / 3600 for v in vehicles)

    # 2. CO2: cleaning emits more per hour than driving without cleaning.
    co2 = sum((v["co2_clean_kg_per_hour"] * t.cleaning_time
               + v["co2_move_kg_per_hour"] * t.movement_time) / 3600
              for v, t in zip(vehicles, times))
    worst_co2 = sum(max(v["co2_clean_kg_per_hour"], v["co2_move_kg_per_hour"]) * horizon / 3600
                    for v in vehicles)

    # Earliest end of cleaning per street over all vehicles.
    completion: dict[int, int] = {}
    for t in times:
        for street_id, end in t.completion.items():
            completion[street_id] = min(end, completion.get(street_id, end))

    # 3. Priority coverage: cleaned length weighted by street priority.
    cleanable = [street for street in instance.streets if street.category in {"M", "O"}]
    cleaned = {street_id for street_id in completion
               if instance.streets[street_id].category in {"M", "O"}}
    priority = {}
    for street in cleanable:
        value = street_values.get(street.id, {}).get("priority", DEFAULT_PRIORITY)
        priority[street.id] = _number(value, f"streets.{street.id}.priority")
    total = sum(priority[s.id] * s.length for s in cleanable)
    covered = sum(priority[s.id] * s.length for s in cleanable if s.id in cleaned)
    priority_score = covered / total if total > 0 else 1.0

    # 4. Workload balance: spread of work times over the whole fleet.
    work = [t.work_time for t in times]
    imbalance = (max(work) - min(work)) if work else 0

    # 5. Service delay: lateness after each street's due time. A street with
    #    a due time that is not cleaned counts as finished at T.
    delay = worst_delay = 0.0
    for street in cleanable:
        due = street_values.get(street.id, {}).get("due_time")
        if due is None:
            continue
        due = _number(due, f"streets.{street.id}.due_time")
        if due > horizon:
            raise ValueError(f"streets.{street.id}.due_time must be <= T ({horizon}), got {due}")
        delay += max(0.0, completion.get(street.id, horizon) - due)
        worst_delay += horizon - due

    raw = {
        "coverage": base.coverage, "efficiency": base.efficiency,
        "cost": cost, "co2": co2, "priority": priority_score,
        "balance": float(imbalance), "delay": delay,
    }
    scores = {
        "coverage": base.coverage, "efficiency": base.efficiency,
        "cost": _ratio_score(cost, worst_cost),
        "co2": _ratio_score(co2, worst_co2),
        "priority": priority_score,
        "balance": _ratio_score(imbalance, horizon),
        "delay": _ratio_score(delay, worst_delay),
    }
    weights = _weights(instance, parameters)
    combined = sum(weights[name] * scores[name] for name in OBJECTIVES) / sum(weights.values())
    return ObjectiveValues(raw, scores, weights, combined)
