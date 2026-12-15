"""Evaluate saved solutions with the extended objective variants.

Usage (from the repository root):
    python scripts/evaluate_extended.py                      # hardened A-E, all algorithms
    python scripts/evaluate_extended.py --cities             # also the 10 hardened cities
    python scripts/evaluate_extended.py --dataset realistic  # the 10 realistic cities
    python scripts/evaluate_extended.py --algorithms greedy dp_memo

Datasets and their saved solutions:
    hardened   data/input/hardened_instances/      data/output/hardened_instances/
    realistic  data/input/realistic_instances/     data/output/realistic_instances/

The solutions directly in data/output/<algorithm>/ are not used: they were
made before the time limits of data/input/syntetic_generated/ changed, and
they exceed the current limits.

The extended parameters of an instance are read from
data/input/extended_instances/<dataset>/<name>.ext.json when that file
exists; otherwise the defaults of clipp/extended/objectives.py are used.
Results are written to data/output/extended_evaluation/<dataset>.csv.
"""

import argparse
import csv
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from clipp.extended.objectives import evaluate_objectives  # noqa: E402
from clipp.route_report import load_saved_routes  # noqa: E402
from clipp.scoring import calculate_score  # noqa: E402

INPUT = ROOT / "data" / "input"
OUTPUT = ROOT / "data" / "output"
EXTENDED = INPUT / "extended_instances"
RESULTS = OUTPUT / "extended_evaluation"
SYNTHETIC = ["instance_A", "instance_B", "instance_C", "instance_D", "instance_E"]
DATASETS = {"hardened": "hardened_instances", "realistic": "realistic_instances"}

COLUMNS = [
    "algorithm", "instance", "parameters", "status", "original_score",
    "coverage", "efficiency", "cost_eur", "co2_kg", "priority",
    "imbalance_s", "delay_s", "cost_score", "co2_score", "balance_score",
    "delay_score", "combined",
]


def instance_path(dataset: str, name: str) -> Path:
    folder = INPUT / DATASETS[dataset]
    if name.startswith("instance_"):
        return folder / "synthetic" / f"{name}.txt"
    return folder / name / "instance.txt"


def solution_path(dataset: str, algorithm: str, name: str) -> Path:
    folder = OUTPUT / DATASETS[dataset]
    if name.startswith("instance_"):
        return folder / "synthetic" / algorithm / f"{name}_solution.txt"
    return folder / algorithm / f"{name}_instance_solution.txt"


def available_algorithms(dataset: str) -> list[str]:
    folder = OUTPUT / DATASETS[dataset]
    found = {path.parent.name for path in folder.glob("*/*_solution.txt")}
    found |= {path.parent.name for path in folder.glob("synthetic/*/*_solution.txt")}
    return sorted(found)


def city_names(dataset: str) -> list[str]:
    return sorted(path.parent.name for path in (INPUT / DATASETS[dataset]).glob("*/instance.txt"))


def load_parameters(dataset: str, name: str) -> tuple[dict, str]:
    path = EXTENDED / dataset / f"{name}.ext.json"
    if not path.exists():
        return {}, "default"
    with open(path, encoding="utf-8") as source:
        return json.load(source), path.name


def evaluate(dataset: str, algorithm: str, name: str) -> dict | None:
    path = solution_path(dataset, algorithm, name)
    if not path.exists():
        return None
    row = {"algorithm": algorithm, "instance": name}
    try:
        parameters, row["parameters"] = load_parameters(dataset, name)
        instance, solution = load_saved_routes(instance_path(dataset, name), path)
        row["original_score"] = calculate_score(instance, solution).score
        values = evaluate_objectives(instance, solution, parameters)
    except (OSError, ValueError, KeyError) as exc:
        row["status"] = f"invalid: {str(exc)[:80]}"
        return row
    raw, scores = values.raw, values.scores
    row.update({
        "status": "valid",
        "coverage": scores["coverage"], "efficiency": scores["efficiency"],
        "cost_eur": raw["cost"], "co2_kg": raw["co2"], "priority": scores["priority"],
        "imbalance_s": raw["balance"], "delay_s": raw["delay"],
        "cost_score": scores["cost"], "co2_score": scores["co2"],
        "balance_score": scores["balance"], "delay_score": scores["delay"],
        "combined": values.combined,
    })
    return row


def _cell(value) -> str:
    return f"{value:.4f}" if isinstance(value, float) else str(value if value is not None else "")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--dataset", choices=sorted(DATASETS), default="hardened")
    parser.add_argument("--algorithms", nargs="+", help="solution folders of the dataset (default: all)")
    parser.add_argument("--cities", action="store_true",
                        help="also evaluate the city instances (always on for realistic)")
    parser.add_argument("--output", type=Path, help="CSV file (default: data/output/extended_evaluation/<dataset>.csv)")
    args = parser.parse_args()

    dataset = args.dataset
    output = args.output or RESULTS / f"{dataset}.csv"
    algorithms = args.algorithms or available_algorithms(dataset)
    names = SYNTHETIC + (city_names(dataset) if args.cities or dataset == "realistic" else [])
    rows = [row for algorithm in algorithms for name in names
            if (row := evaluate(dataset, algorithm, name)) is not None]
    if not rows:
        print("No saved solutions found.", file=sys.stderr)
        return 1

    output.parent.mkdir(parents=True, exist_ok=True)
    with open(output, "w", newline="", encoding="utf-8") as target:
        writer = csv.DictWriter(target, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows({key: _cell(row.get(key)) for key in COLUMNS} for row in rows)

    shown = ["algorithm", "instance", "original_score", "cost_eur", "co2_kg",
             "imbalance_s", "combined", "status"]
    print("  ".join(f"{column:>14}" for column in shown))
    for row in rows:
        print("  ".join(f"{_cell(row.get(column))[:14]:>14}" for column in shown))
    print(f"\n{len(rows)} solutions written to {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
