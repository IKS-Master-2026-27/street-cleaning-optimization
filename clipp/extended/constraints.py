"""Hard constraints and soft penalties of the extended problem.

Hard constraints (a violation makes the solution infeasible):
    time_window    a street is cleaned only inside its time window
    compatibility  a vehicle only drives on streets at least as wide as it needs
    tank           a vehicle never cleans with less water than the street needs

Soft constraints (a penalty in [0, 1], 0 is best):
    preference     cleaning starts far from the preferred time of a street
    noise          noise-sensitive streets are cleaned during the quiet hours

Definitions and examples: docs/extended/constraints.md.
"""

from dataclasses import dataclass

from ..parser import Instance
from ..solver import Solution
from .model import street_parameters
from .simulate import replay_route

HARD = ("time_window", "compatibility", "tank")
SOFT = ("preference", "noise")


@dataclass(frozen=True)
class ConstraintReport:
    violations: dict[str, list[str]]  # hard constraint -> one message per violation
    penalties: dict[str, float]       # soft constraint -> penalty in [0, 1]

    @property
    def violation_counts(self) -> dict[str, int]:
        return {name: len(messages) for name, messages in self.violations.items()}

    @property
    def feasible(self) -> bool:
        return not any(self.violations.values())


def _overlap(start: float, end: float, window: list) -> float:
    return max(0.0, min(end, window[1]) - max(start, window[0]))


def check_constraints(instance: Instance, solution: Solution, parameters: dict | None = None) -> ConstraintReport:
    """Check the hard constraints and compute the soft penalties of a solution."""
    parameters = parameters or {}
    horizon = instance.max_time
    streets = street_parameters(parameters)
    vehicles = parameters.get("vehicle_types", {})
    violations = {name: [] for name in HARD}
    first_start: dict[int, int] = {}
    quiet = parameters.get("quiet_hours")
    noisy_time = 0.0

    for route in solution.routes:
        replay = replay_route(instance, route, parameters)
        minimum = vehicles.get(route.vehicle_type, {}).get("min_street_width", 0)
        name = f"Vehicle {route.vehicle_id} ({route.vehicle_type})"
        for step in replay.steps:
            values = streets.get(step.street_id, {})
            if values.get("width", minimum) < minimum:
                violations["compatibility"].append(
                    f"{name}: street {step.street_id} is {values['width']} m wide, needs {minimum} m")
            if not step.cleaned:
                continue
            first_start[step.street_id] = min(step.start, first_start.get(step.street_id, step.start))
            window = values.get("time_window")
            if window and (step.start < window[0] or step.end > window[1]):
                violations["time_window"].append(
                    f"{name}: street {step.street_id} cleaned {step.start}-{step.end} s, window {window}")
            if step.water_needed > step.water_before + 1e-9:
                violations["tank"].append(
                    f"{name}: street {step.street_id} needs {step.water_needed:g} L, "
                    f"{step.water_before:g} L left")
            if quiet and values.get("noise_sensitive"):
                noisy_time += _overlap(step.start, step.end, quiet)

    cleanable = [street for street in instance.streets if street.category in {"M", "O"}]

    # Preference: distance between the cleaning start and the preferred time.
    # A street that is not cleaned counts with the largest possible distance.
    deviation = worst = 0.0
    for street in cleanable:
        preferred = streets.get(street.id, {}).get("preferred_time")
        if preferred is None:
            continue
        largest = max(preferred, horizon - preferred)
        start = first_start.get(street.id)
        deviation += largest if start is None else min(largest, abs(start - preferred))
        worst += largest

    # Noise: share of the noise-sensitive cleaning time that falls in quiet hours.
    sensitive_time = sum(street.time for street in cleanable
                         if streets.get(street.id, {}).get("noise_sensitive"))

    penalties = {
        "preference": deviation / worst if worst > 0 else 0.0,
        "noise": min(1.0, noisy_time / sensitive_time) if sensitive_time > 0 else 0.0,
    }
    return ConstraintReport(violations, penalties)
