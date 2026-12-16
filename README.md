# Street Cleaning Optimization

This repository is being developed for an Advanced Algorithms course project on a **Street Cleaning Optimization Problem** based on graph-routing and coverage algorithms.

The goal is to find efficient routes for a fleet of street-cleaning vehicles while considering operational constraints such as time, street priority, vehicle capabilities, and available resources.

The project is designed to work with different street networks and should not depend on a specific city. A city is represented as input data, allowing the same algorithms to be tested on small networks as well as large urban areas.

## Problem Overview

A city is represented as a graph:

- **Vertices** represent street intersections.
- **Edges** represent streets.
- Streets may be one-way or bidirectional.
- Streets may have different traversal times, lengths, and cleaning requirements.
- Vehicles start from a common depot and return to the depot after completing their route.

Streets can have different roles:

- **Mandatory streets** must be cleaned.
- **Optional streets** provide additional value when cleaned.
- **Connector streets** are used for movement through the network but do not directly contribute to the cleaning objective.

The fleet may contain different vehicle types with different capabilities and resource limitations.

The main objective is to generate routes that satisfy the required constraints while maximizing useful street coverage and minimizing unnecessary travel and resource usage.

The problem is computationally difficult and is intended to be approached using graph algorithms, heuristics, approximation methods, and other optimization techniques.

## Run the deterministic CLIPP baseline

Requires Python 3.10 or newer. No third-party Python packages are required.
Run from the repository root:

```powershell
python main.py
# Or specify another instance
python main.py data/input/syntetic_generated/instance_E.txt
```

The default input is `data/input/syntetic_generated/instance_E.txt`. Valid solutions are written to
`data/output/<instance-name>_solution.txt`. A greedy assignment failure is reported
with diagnostics and a nonzero exit status. The current implementation may take
several minutes on instance_E because shortest paths are recomputed for candidates.

The supplied instance_E solution was accepted by the external validator with all
356 mandatory streets and 91 optional streets cleaned, at score 0.58363268951526.
See [the baseline notes](docs/greedy-baseline.md) for the algorithm and formats.

## Operational route report

In InstanceLab, open **Route report** and choose an instance and a saved
solution. Select a route to inspect its cleaned street IDs. Download the table
as CSV to compare routes outside the dashboard.

Analyze a saved solution using its matching instance file. The report is printed
to the terminal. Add `> report.txt` to save it.

```bash
python scripts/report_solution.py data/input/syntetic_generated/instance_A.txt data/output/greedy/instance_A_solution.txt
```

Use `python main.py data/input/syntetic_generated/instance_A.txt --report` to
print the same report when solving an instance.

Each vehicle's report shows route distance in metres, work time in seconds
against the instance limit, time spent cleaning and moving without cleaning,
counts and IDs of mandatory and optional streets cleaned, and depot return
status. Fleet coverage counts each cleaned street once across all vehicles.

The CLIPP solution format records cleaned street IDs. As in the visualization,
the report assigns cleaning to the first traversal of each listed street by
that vehicle. Work time sums the modeled time of every traversal, and the
distance and time after the last inferred cleaning include the remaining route
to the depot. Idle vehicles are reported separately. Saved routes with an open
end or an exceeded time limit can be inspected. A move with multiple possible
streets is rejected because a saved route records only its junctions.

## Publishing algorithm results

Every algorithm's results are compared in InstanceLab, which reads them from
`data/output/`. Please publish the results of your algorithm as follows.

1. Register the algorithm in `main.py` under `ALGORITHMS`, for example
   `"greedy-lookahead": greedy_lookahead.solve`.
2. Run it with `main.py` on **all 15 reference instances**:

   ```powershell
   # 5 synthetic instances: instance_A ... instance_E
   python main.py data/input/syntetic_generated/instance_A.txt --algorithm <algorithm-name>

   # 10 real cities: Johannesburg, Ljubljana, New-York, Presheva, Prishtina,
   # Shkupi, Sydney, Tirana, Ulqini, Vienna
   python main.py data/input/real_instances/Presheva/instance.txt --algorithm <algorithm-name>
   ```

   `main.py` validates the solution and writes it only when it is valid, to
   `data/output/<algorithm_name>/` (`-` becomes `_`, so `dp-simple` writes to
   `data/output/dp_simple/`). File names are created automatically:
   `instance_A_solution.txt` for synthetic instances and
   `Presheva_instance_solution.txt` for real cities.
3. Commit all 15 `*_solution.txt` files in `data/output/<algorithm_name>/`.
   If git still ignores the files (old checkout), use
   `git add -f data/output/<algorithm_name>/`.

Rules:

- Publish results for **all 15 instances**. An algorithm with missing or
  invalid solutions is excluded from the comparison.
- Do not modify the instance files in `data/input/`.
- `greedy` is the exception: `main.py` writes its solutions directly to
  `data/output/`. Move them to `data/output/greedy/` before committing.
- If your algorithm cannot produce a valid solution for an instance, report it
  to the team instead of committing a partial set.

## MILP: cold start vs warm start

`tools/milp/` runs the existing CLIPP competition MILP model (OR-Tools CP-SAT,
copied unchanged into `tools/milp/third_party/clipp_cpsat/`) in two variants:
from scratch (cold) and with the Dynamic Programming solution as a hint (warm).
It reports time, time to the first valid solution, objective, lower/upper
bound, gap, improvement over the seed and outcome for both.

```powershell
pip install -r tools/milp/requirements.txt
python tools/milp/run.py --background
```

See [tools/milp/README.md](tools/milp/README.md) and the results report
[tools/milp/docs/report.md](tools/milp/docs/report.md). Results are in
`tools/milp/results/`; open `tools/milp/results/viewer.html` in a browser for an
interactive view of all runs (`python tools/milp/viewer.py` rebuilds it).

### Realistic instances (main comparison)

The main comparison uses `data/input/realistic_instances/` (the same ten cities with
a workload-scaled fleet and time limit). Their file names are the same as those of
`real_instances`, so publish them in a separate folder with:

```powershell
python scripts/run_realistic.py --algorithm <algorithm-name>
python scripts/validate_solution.py --algorithm <algorithm_name> --realistic
```

This validates every solution and writes it to
`data/output/realistic_instances/<algorithm_name>/<City>_instance_solution.txt`,
and appends score and run time to `data/output/realistic_instances/results.csv`.
Commit all 10 files. The old 15-instance set above stays available as an
optional view in InstanceLab.

## Extended problem: new objectives and constraints

The extended problem keeps the original CLIPP instances and adds five
objective variants (operational cost, CO2 emissions, priority coverage,
workload balance, service delay) and five constraints (hard: time windows,
vehicle–street compatibility, tank capacity with refill points; soft:
preferred cleaning times, noise in sensitive zones). The new parameters are
stored next to each instance in `data/input/extended_instances/<dataset>/<name>.ext.json`;
the `.txt` files are unchanged, so every solver still runs on them. No new
algorithm is added: the saved solutions of the other algorithms are evaluated
against the extended model.

```powershell
python scripts/make_extended_instances.py              # generate and check the test instances
python scripts/evaluate_extended.py --cities           # hardened A-E and cities
python scripts/evaluate_extended.py --dataset realistic
python -m unittest tests.test_extended_objectives tests.test_extended_constraints tests.test_extended_instances
```

See [docs/extended-problem-specification.md](docs/extended-problem-specification.md).
Results are in `data/output/extended_evaluation/`.

## InstanceLab

InstanceLab is an analysis dashboard for the CLIPP instances and the published
algorithm results. It validates every instance (including the time-limit T
check), extracts 26 instance features, shows a 2D PCA instance space and
compares algorithm scores and execution times. It only reads `data/input/`
and `data/output/`; it never modifies them.

```powershell
cd tools\instancelab
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
streamlit run app.py
```

See [tools/instancelab/README.md](tools/instancelab/README.md) for details.

## Project Structure

```text
street-cleaning-optimization/
├── main.py
├── clipp/
│   ├── __init__.py
│   ├── parser.py
│   ├── graph.py
│   ├── solver.py
│   ├── validator.py
│   ├── scoring.py
│   └── output.py
├── data/
│   ├── input/
│   └── output/
├── tests/
├── docs/
├── visualization/
│   ├── public/
│   └── src/
├── tools/
│   └── instancelab/
├── README.md
└── CONTRIBUTING.md
```

### `clipp/`

The Python package separates parsing, graph routing, greedy solving, validation,
scoring, and output. `main.py` coordinates these modules. The visualization remains
separate; it does not need to be installed to run the Python solver.

### `visualization/`

Contains the Three.js application used to visualize the street network and calculated routes.

The visualization is kept separate from the routing and optimization logic.
It runs an algorithm on a real city's instance and replays the solution in 3D.
See [visualization/README.md](visualization/README.md):

```powershell
python visualization/pipeline/build.py Presheva   # prepares the app (runs the greedy only if no solution exists)
cd visualization; npm install; npm run dev
```

```text
City Data
    ↓
Graph
    ↓
Algorithms
    ↓
Routes / Results
    ↓
Visualization
```

### `data/`

Contains input datasets and generated results.

```text
data/input/
```

Contains city and street-network datasets.

Different cities or generated graph instances can be stored independently.

Example:

```text
data/input/
├── small-city/
├── medium-city/
└── large-city/
```

```text
data/output/
```

Contains generated routes and algorithm results.

### `tests/`

Contains tests for the graph model, algorithms, constraints, and route calculations.

### `docs/`

Contains project documentation, problem definitions, algorithm notes, complexity analysis, and experiment results.

## Scalability

The project should support different graph sizes without being designed around one specific city.

Algorithms can therefore be evaluated using:

- Small test graphs
- Medium-sized city networks
- Large city networks

This allows different approaches to be compared in terms of:

- Solution quality
- Total distance
- Street coverage
- Resource usage
- Execution time
- Scalability

## Git Workflow

The `main` branch contains the stable version of the project.

Do not work directly on `main`.

Before starting new work:

```bash
git checkout main
git pull
```

Create a branch for your task:

```bash
git checkout -b feature/your-feature-name
```

Examples:

```text
feature/graph-model
feature/routing-algorithm
feature/fleet-model
feature/threejs-visualization
feature/city-data-import
```

After finishing your work:

```bash
git add .
git commit -m "feat: add graph model"
git push -u origin feature/your-feature-name
```

Then create a Pull Request or Merge Request:

```text
feature/your-feature-name
        ↓
       main
```

Changes should be reviewed before being merged.

## Git Rules

- Do not push directly to `main`.
- Create one branch per task or feature.
- Pull the latest `main` before starting new work.
- Keep commits clear and focused.
- Create a Pull Request or Merge Request when the work is ready.
- Delete the branch after it has been merged.
