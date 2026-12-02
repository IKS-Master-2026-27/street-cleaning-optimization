"""Run the dynamic-programming solver (Solution A) with its full report.

`python main.py --algorithm dp-simple` is the normal way to run the solver;
this tool adds the options and checks that main.py does not have:

    python scripts/run_dp.py <instance> [<instance> ...] [--output-dir DIR] [--csv FILE]

--csv appends one line per instance (status, score, time) to FILE.

Every solution is checked twice (the repository's validator/scorer and the
independent validator in clipp/dp/objective.py) and compared with the provable
upper bound from clipp/dp/bounds.py. The solver is deterministic and replaces
a stored solution only if it is better.
"""

import argparse
import csv
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from clipp.dp.bounds import upper_bound  # noqa: E402
from clipp.dp.distances import Oracle  # noqa: E402
from clipp.dp.io import read_problem  # noqa: E402
from clipp.dp.objective import additive_score, save_if_better, to_repo_solution  # noqa: E402
from clipp.parser import parse_instance  # noqa: E402
from clipp.scoring import calculate_score  # noqa: E402
from clipp.validator import validate_solution  # noqa: E402


def run(path: str, method: str, output_dir: str | None,
        quiet: bool = False) -> dict:
    say = (lambda *a: None) if quiet else print
    t0 = time.perf_counter()
    problem = read_problem(path)
    oracle = Oracle(problem)
    say(f"{problem.name}: N={problem.num_junctions} M={problem.num_streets} "
        f"C={problem.num_vehicles} T={problem.time_limit} alpha={problem.alpha}")
    from clipp.dp.simple import solve_simple
    result = solve_simple(problem, oracle)
    for line in result.log:
        say(f"  {line}")

    ev = result.evaluation
    repo_errors = []
    repo_score = None
    try:
        instance = parse_instance(path)
        solution = to_repo_solution(problem, result.routes)
        repo_errors = validate_solution(instance, solution)
        if not repo_errors:
            repo_score = calculate_score(instance, solution).score
    except ValueError as exc:  # e.g. official layout with coordinates
        repo_errors = [f"repository parser: {exc}"]
    bound = upper_bound(problem, oracle)
    status = "VALID" if ev.valid and not repo_errors else "INVALID"
    say(f"Solution {method}: {status}")
    for error in list(ev.errors)[:10] + list(repo_errors)[:10]:
        say(f"  ! {error}")
    say(f"Score {ev.score:.10f}  (coverage {ev.coverage:.4f}, efficiency {ev.efficiency:.4f}, "
        f"waste {ev.waste:g})")
    if repo_score is not None:
        say(f"Repository scoring.py: {repo_score:.10f}   additive identity: "
            f"{additive_score(problem, result.routes):.10f}")
    gap = max(0.0, (bound - ev.score) / bound) if bound > 0 else 0.0
    say(f"Upper bound {bound:.10f}  gap {100 * gap:.2f}%   time {time.perf_counter() - t0:.1f}s")

    output = None
    if status == "VALID" and output_dir:
        output = Path(output_dir) / f"{problem.name}_solution.txt"
        written, previous = save_if_better(problem, result.routes, output)
        if written:
            say(f"Output: {output}" + (f"  (improved from {previous:.10f})" if previous is not None else ""))
        else:
            say(f"Output: kept {output}  (stored score {previous:.10f} is at least as good)")
    return {
        "instance": problem.name, "method": method, "valid": status == "VALID",
        "score": ev.score, "coverage": ev.coverage, "efficiency": ev.efficiency,
        "upper_bound": bound, "gap": gap, "seconds": time.perf_counter() - t0,
        "output": str(output) if output else None,
    }


CSV_FIELDS = ["instance", "algorithm", "status", "score", "coverage", "efficiency",
              "upper_bound", "seconds", "note"]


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
    parser.add_argument("--output-dir", default=None,
                        help="default: data/output/dp_simple")
    parser.add_argument("--csv", default=None, help="append one result line per instance")
    args = parser.parse_args()
    out = args.output_dir or str(ROOT / "data/output" / "dp_simple")
    ok = True
    for path in args.instance:
        name = Path(path).stem
        if name == "instance":
            name = f"{Path(path).parent.name}_instance"
        row = {"instance": name, "algorithm": "dp-simple", "note": ""}
        started = time.perf_counter()
        try:
            result = run(path, "simple", out)
        except (OSError, ValueError) as exc:
            print(f"ERROR: {exc}")
            ok = False
            row.update(status="FAILED", seconds=f"{time.perf_counter() - started:.1f}",
                       note=f"{type(exc).__name__}: {exc}"[:300])
        else:
            ok &= result["valid"]
            row.update(status="VALID" if result["valid"] else "INVALID",
                       score=f"{result['score']:.6f}", coverage=f"{result['coverage']:.6f}",
                       efficiency=f"{result['efficiency']:.6f}",
                       upper_bound=f"{result['upper_bound']:.6f}",
                       seconds=f"{result['seconds']:.1f}")
        if args.csv:
            log_row(Path(args.csv), row)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
