"""Run the greedy solver on several instances and store the results.

`python main.py <instance>` is the normal way to run the greedy solver, but it
writes greedy solutions straight into data/output/ with the same file names for
every dataset. This tool writes them to a chosen folder and logs a CSV line:

    python scripts/run_greedy.py <instance> [<instance> ...] --output-dir DIR [--csv FILE]

Every solution is checked by the repository's validator (clipp/validator.py)
and scored with clipp/scoring.py. Only valid solutions are written.
"""

import argparse
import csv
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from clipp.output import write_solution  # noqa: E402
from clipp.parser import parse_instance  # noqa: E402
from clipp.scoring import calculate_score  # noqa: E402
from clipp.solver import GreedyAssignmentError, solve  # noqa: E402
from clipp.validator import validate_solution  # noqa: E402

CSV_FIELDS = ["instance", "algorithm", "status", "score", "coverage", "efficiency",
              "mandatory_cleaned", "seconds", "note"]


def instance_name(path: str) -> str:
    name = Path(path).stem
    if name == "instance":
        name = f"{Path(path).parent.name}_instance"
    return name


def run(path: str, output_dir: Path) -> dict:
    row = {"instance": instance_name(path), "algorithm": "greedy", "note": ""}
    started = time.perf_counter()
    instance = parse_instance(path)
    mandatory = {s.id for s in instance.streets if s.category == "M"}
    try:
        solution = solve(instance)
    except GreedyAssignmentError as exc:
        row.update(status="FAILED", seconds=round(time.perf_counter() - started, 2),
                   note=f"greedy assignment failed: {len(exc.reasons)} reasons")
        return row
    seconds = round(time.perf_counter() - started, 2)
    errors = validate_solution(instance, solution)
    cleaned = {s for r in solution.routes for s in r.cleaned_street_ids}
    row.update(seconds=seconds, mandatory_cleaned=f"{len(cleaned & mandatory)}/{len(mandatory)}")
    if errors:
        row.update(status="INVALID", note="; ".join(errors[:3]))
        return row
    score = calculate_score(instance, solution)
    write_solution(solution, output_dir / f"{row['instance']}_solution.txt")
    row.update(status="VALID", score=score.score, coverage=score.coverage,
               efficiency=score.efficiency)
    return row


def log_row(path: Path, row: dict) -> None:
    new = not path.exists()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", newline="") as handle:
        writer = csv.DictWriter(handle, CSV_FIELDS)
        if new:
            writer.writeheader()
        writer.writerow(row)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("instance", nargs="+")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--csv", default=None, help="append one result line per instance")
    args = parser.parse_args()
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    ok = True
    for path in args.instance:
        try:
            row = run(path, output_dir)
        except (OSError, ValueError) as exc:
            row = {"instance": instance_name(path), "algorithm": "greedy",
                   "status": "ERROR", "note": str(exc)}
        ok &= row["status"] == "VALID"
        print(f"{row['instance']}: {row['status']} score={row.get('score', '-')} "
              f"mandatory={row.get('mandatory_cleaned', '-')} time={row.get('seconds', '-')}s "
              f"{row['note']}", flush=True)
        if args.csv:
            log_row(Path(args.csv), row)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
