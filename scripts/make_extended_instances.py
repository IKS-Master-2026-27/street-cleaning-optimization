"""Generate the extended parameters (<name>.ext.json) of the test instances.

Usage (from the repository root):
    python scripts/make_extended_instances.py                    # default test set
    python scripts/make_extended_instances.py --dataset hardened --names instance_A Prishtina
    python scripts/make_extended_instances.py --check-only       # check the saved files

The base instances are not changed. For each one the script writes
data/input/extended_instances/<dataset>/<name>.ext.json and checks it with
clipp/extended/instance_check.py. The values are drawn with a fixed seed per
instance, so running the script again gives the same files.
"""

import argparse
from pathlib import Path
import random
import sys
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from clipp.extended.instance_check import (  # noqa: E402
    check_extended_instance, cleaning_window, orientations, travel_times,
)
from clipp.extended.model import load_extended_parameters, save_extended_parameters  # noqa: E402
from clipp.parser import Instance, parse_instance  # noqa: E402

INPUT = ROOT / "data" / "input"
OUTPUT = INPUT / "extended_instances"
DATASETS = {"hardened": "hardened_instances", "realistic": "realistic_instances"}
SYNTHETIC = ["instance_A", "instance_B", "instance_C", "instance_D", "instance_E"]
SMALL_CITIES = ["Presheva", "Prishtina", "Ulqini"]
DEFAULT_NAMES = {"hardened": SYNTHETIC + SMALL_CITIES, "realistic": SMALL_CITIES}

VEHICLES = {
    "S": {"fixed_cost": 50, "cost_per_hour": 35, "co2_clean_kg_per_hour": 19,
          "co2_move_kg_per_hour": 13, "tank_liters": 600, "min_street_width": 2.5},
    "M": {"fixed_cost": 70, "cost_per_hour": 45, "co2_clean_kg_per_hour": 27,
          "co2_move_kg_per_hour": 19, "tank_liters": 900, "min_street_width": 3.0},
    "L": {"fixed_cost": 90, "cost_per_hour": 60, "co2_clean_kg_per_hour": 38,
          "co2_move_kg_per_hour": 27, "tank_liters": 1200, "min_street_width": 3.5},
}
OBJECTIVE_WEIGHTS = {"coverage": 0.2, "efficiency": 0.1, "cost": 0.15, "co2": 0.15,
                     "priority": 0.15, "balance": 0.1, "delay": 0.15}
PENALTY_WEIGHTS = {"preference": 0.05, "noise": 0.1}

# Share of the mandatory and optional streets that get each attribute.
RATES = {"priority_3": 0.10, "priority_2": 0.20, "due_time": 0.15, "time_window": 0.08,
         "preferred_time": 0.10, "noise_sensitive": 0.05, "narrow": 0.10}


def instance_path(dataset: str, name: str) -> Path:
    folder = INPUT / DATASETS[dataset]
    if name.startswith("instance_"):
        return folder / "synthetic" / f"{name}.txt"
    return folder / name / "instance.txt"


def output_path(dataset: str, name: str) -> Path:
    return OUTPUT / dataset / f"{name}.ext.json"


def _seed(base: int, dataset: str, name: str) -> int:
    return base + zlib.crc32(f"{dataset}/{name}".encode())


def generate(instance: Instance, base_name: str, seed: int, narrow_rate: float) -> dict:
    rng = random.Random(seed)
    horizon = instance.max_time
    start_from, back = travel_times(instance)

    candidates = [j for j in range(instance.num_junctions)
                  if j != instance.depot and start_from[j] + back[j] <= horizon]
    count = min(50, max(1, round(0.02 * instance.num_junctions)), len(candidates))
    refill = [instance.depot] + sorted(rng.sample(candidates, count))

    streets: dict[str, dict] = {}
    for street in instance.streets:
        if street.category == "C":
            continue
        earliest_end = min(start_from[entry] + street.time for entry, _ in orientations(street))
        if earliest_end > horizon:
            continue
        values = {}
        draw = rng.random()
        if draw < RATES["priority_3"]:
            values["priority"] = 3
        elif draw < RATES["priority_3"] + RATES["priority_2"]:
            values["priority"] = 2
        if rng.random() < RATES["due_time"]:
            values["due_time"] = min(horizon, round(earliest_end * rng.uniform(1.5, 3.0)))
        if rng.random() < RATES["time_window"]:
            if rng.random() < 0.6:  # clean before a deadline, e.g. a market opening
                window = [0, min(horizon, round(earliest_end * rng.uniform(2.0, 4.0)))]
            else:                   # clean only after a given time, e.g. shops closed
                window = [round(horizon * rng.uniform(0.3, 0.6)), horizon]
            if cleaning_window(street, start_from, back, horizon, window):
                values["time_window"] = window
        if rng.random() < RATES["preferred_time"]:
            values["preferred_time"] = round(horizon * rng.uniform(0.0, 0.9))
        if rng.random() < RATES["noise_sensitive"]:
            values["noise_sensitive"] = True
        if street.category == "O" and rng.random() < narrow_rate:
            values["width"] = round(rng.uniform(2.5, 3.4), 1)
        if values:
            streets[str(street.id)] = values

    return {
        "base_instance": base_name,
        "seed": seed,
        "vehicle_types": VEHICLES,
        "refill_nodes": refill,
        "quiet_hours": [round(0.3 * horizon), round(0.7 * horizon)],
        "streets": streets,
        "objective_weights": OBJECTIVE_WEIGHTS,
        "penalty_weights": PENALTY_WEIGHTS,
    }


def make(dataset: str, name: str, base_seed: int) -> tuple[Path, list[str]]:
    source = instance_path(dataset, name)
    instance = parse_instance(source)
    seed = _seed(base_seed, dataset, name)
    narrow_rate = RATES["narrow"]
    for _ in range(4):  # fewer narrow streets if they cut off a mandatory street
        parameters = generate(instance, str(source.relative_to(ROOT).as_posix()), seed, narrow_rate)
        errors = check_extended_instance(instance, parameters)
        if not errors:
            break
        narrow_rate /= 2
    else:
        parameters = generate(instance, str(source.relative_to(ROOT).as_posix()), seed, 0.0)
        errors = check_extended_instance(instance, parameters)
    target = output_path(dataset, name)
    if not errors:
        save_extended_parameters(parameters, target)
    return target, errors


def check(dataset: str, name: str) -> tuple[Path, list[str]]:
    target = output_path(dataset, name)
    try:
        parameters = load_extended_parameters(target)
    except (OSError, ValueError) as exc:
        return target, [str(exc)]
    return target, check_extended_instance(parse_instance(instance_path(dataset, name)), parameters)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--dataset", choices=[*sorted(DATASETS), "all"], default="all")
    parser.add_argument("--names", nargs="+", help="instances, e.g. instance_A Prishtina (default: test set)")
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--check-only", action="store_true", help="only check the saved files")
    args = parser.parse_args()

    datasets = sorted(DATASETS) if args.dataset == "all" else [args.dataset]
    failed = 0
    for dataset in datasets:
        names = args.names or DEFAULT_NAMES[dataset]
        for name in names:
            if not instance_path(dataset, name).exists():
                continue
            target, errors = check(dataset, name) if args.check_only else make(dataset, name, args.seed)
            print(f"{'OK     ' if not errors else 'INVALID'} {target.relative_to(ROOT).as_posix()}")
            for error in errors[:5]:
                print(f"    {error}")
            failed += bool(errors)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
