"""Run one algorithm on a folder of instances and write one CSV row per instance.

    python scripts/benchmark_instances.py --algorithm postman \\
        --instances ../street-cleaning-optimization-test-instances/instances \\
        --out data/output/test_instances_100/postman/results.csv --jobs 4

Each instance is a folder with an `instance.txt`. Instances already in the CSV
are skipped, so an interrupted run can be started again. `--solutions DIR`
also writes every valid solution as `<instance>_solution.txt`.

`cap` is the highest score any valid solution can reach: every mandatory street
plus every optional street that raises the score, cleaned by the largest vehicle
type of the fleet. It is exact when all vehicles are of one type.
"""

import argparse
import csv
import sys
import time
from importlib import import_module
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from clipp.output import write_solution  # noqa: E402
from clipp.parser import parse_instance  # noqa: E402
from clipp.scoring import calculate_score  # noqa: E402
from clipp.solver import VEHICLE_CAPACITIES  # noqa: E402
from clipp.validator import validate_solution  # noqa: E402

MODULES = {
    "postman": "clipp.postman",
    "recursive": "clipp.recursive",
    "recursive-enum": "clipp.recursive_enum",
    "dp-memo": "clipp.dp.memo",
    "dp-simple": "clipp.dp.simple",
}
COLUMNS = ["instance", "junctions", "streets", "vehicles", "status", "score", "cap",
           "gap", "routes_used", "fleet_time_used", "seconds", "note"]


def score_cap(instance) -> float:
    capacity = max(VEHICLE_CAPACITIES[t] for t in instance.vehicle_types)
    eligible = [s for s in instance.streets if s.category in "MO"]
    l_max = sum(s.length for s in eligible)
    w_max = sum((30 - s.requirement) * s.length / 1000 for s in eligible)
    alpha = instance.water_waste_penalty
    total = 1.0 - alpha
    for s in eligible:
        gain = alpha * s.length / l_max if l_max else 0.0
        if w_max > 0:
            gain -= (1 - alpha) * (capacity - s.requirement) * s.length / 1000 / w_max
        if s.category == "M" or (gain > 0 and s.requirement <= capacity):
            total += gain
    return total


def run(job) -> dict:
    algorithm, folder, solutions = job
    instance = parse_instance(folder / "instance.txt")
    row = {"instance": folder.name, "junctions": instance.num_junctions,
           "streets": instance.num_streets, "vehicles": instance.num_vehicles,
           "cap": f"{score_cap(instance):.6f}"}
    started = time.perf_counter()
    try:
        solution = import_module(MODULES[algorithm]).solve(instance)
        errors = validate_solution(instance, solution)
    except Exception as exc:  # a solver failure is a result, not a crash
        row.update(status="FAILED", note=f"{type(exc).__name__}: {exc}"[:200])
    else:
        if errors:
            row.update(status="INVALID", note=errors[0][:200])
        else:
            score = calculate_score(instance, solution).score
            used = sum(route.total_time for route in solution.routes)
            row.update(
                status="VALID", score=f"{score:.6f}",
                gap=f"{max(0.0, float(row['cap']) - score):.6f}",
                routes_used=sum(1 for route in solution.routes if route.street_ids),
                fleet_time_used=f"{used / (instance.num_vehicles * instance.max_time):.3f}")
            if solutions:
                write_solution(solution, solutions / f"{folder.name}_solution.txt")
    row["seconds"] = f"{time.perf_counter() - started:.2f}"
    return row


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--algorithm", choices=sorted(MODULES), required=True)
    parser.add_argument("--instances", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--solutions", type=Path)
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--only", nargs="*", help="instance folder names")
    args = parser.parse_args()

    done = set()
    if args.out.exists():
        with args.out.open(newline="", encoding="utf-8") as source:
            done = {row["instance"] for row in csv.DictReader(source)}
    folders = sorted((f for f in args.instances.iterdir()
                      if (f / "instance.txt").exists() and f.name not in done
                      and (not args.only or f.name in args.only)),
                     key=lambda f: (f / "instance.txt").stat().st_size)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    new_file = not args.out.exists()
    with args.out.open("a", newline="", encoding="utf-8") as target:
        writer = csv.DictWriter(target, fieldnames=COLUMNS)
        if new_file:
            writer.writeheader()
        jobs = [(args.algorithm, folder, args.solutions) for folder in folders]
        with Pool(args.jobs) as pool:
            for row in pool.imap_unordered(run, jobs):
                writer.writerow(row)
                target.flush()
                print(f"{row['instance']}: {row['status']} score={row.get('score', '-')} "
                      f"gap={row.get('gap', '-')} {row['seconds']}s")
    with args.out.open(newline="", encoding="utf-8") as source:
        rows = list(csv.DictReader(source))
    valid = [row for row in rows if row["status"] == "VALID"]
    at_cap = sum(1 for row in valid if float(row["gap"]) < 5e-7)
    print(f"{len(rows)} instances: {len(valid)} valid, {at_cap} at the cap, "
          f"{sum(float(row['seconds']) for row in rows):.0f} s in total")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
