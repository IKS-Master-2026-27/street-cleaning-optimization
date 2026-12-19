"""Tests for the extended objective variants on the CLIPP example instance.

The instance and submission are the example of the CLIPP problem definition
(6 junctions, 10 streets, T = 300 s, vehicles S M L). Expected values are
computed by hand in docs/extended/objectives.md.
"""

import csv
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from clipp.extended.objectives import evaluate_objectives, route_times
from clipp.parser import Instance, Street
from clipp.scoring import calculate_score
from clipp.solver import Solution, VehicleRoute

ROOT = Path(__file__).resolve().parents[1]


def example_instance() -> Instance:
    rows = [
        (0, 1, 2, 30, 200, "M", 10), (1, 3, 2, 25, 150, "O", 10),
        (1, 2, 2, 35, 300, "M", 20), (0, 3, 1, 20, 0, "C", 0),
        (3, 5, 2, 15, 100, "O", 10), (2, 4, 2, 30, 250, "M", 30),
        (3, 4, 2, 40, 350, "O", 20), (4, 5, 2, 20, 0, "C", 0),
        (5, 2, 2, 45, 400, "O", 30), (5, 0, 2, 25, 0, "C", 0),
    ]
    streets = [Street(i, *row) for i, row in enumerate(rows)]
    return Instance(6, 10, 300, 3, 0, 0.5, streets, ["S", "M", "L"])


def example_solution() -> Solution:
    return Solution([
        VehicleRoute(0, "S", 10, 0, [0, 1, 3, 5, 0], 95, [0, 1, 4, 9], [0, 1, 4]),
        VehicleRoute(1, "M", 20, 0, [0, 1, 2, 4, 5, 0], 140, [0, 2, 5, 7, 9], [2]),
        VehicleRoute(2, "L", 30, 0, [0, 1, 2, 4, 5, 2, 4, 5, 0], 235,
                     [0, 2, 5, 7, 8, 5, 7, 9], [5, 8]),
    ])


# One euro and one kg CO2 per second keep the hand calculation simple.
SIMPLE_VEHICLE = {"fixed_cost": 100, "cost_per_hour": 3600,
                  "co2_clean_kg_per_hour": 3600, "co2_move_kg_per_hour": 1800}
PARAMETERS = {
    "vehicle_types": {"S": SIMPLE_VEHICLE, "M": SIMPLE_VEHICLE, "L": SIMPLE_VEHICLE},
    "streets": {
        "2": {"due_time": 100},
        "6": {"priority": 3, "due_time": 200},
        "8": {"priority": 3, "due_time": 100},
    },
    "objective_weights": {"cost": 1, "co2": 1, "priority": 1, "balance": 1, "delay": 1},
}
# Preferred times and noise for objectives 6 and 7 (docs/extended/objectives.md).
SOFT_PARAMETERS = {
    "quiet_hours": [100, 200],
    "streets": {
        "1": {"noise_sensitive": True},
        "6": {"preferred_time": 200},
        "8": {"preferred_time": 100, "noise_sensitive": True},
    },
}


class ExtendedObjectiveTests(unittest.TestCase):
    def setUp(self):
        self.instance = example_instance()
        self.solution = example_solution()

    def test_route_times_use_first_traversal_for_cleaning(self):
        times = [route_times(self.instance, route) for route in self.solution.routes]
        self.assertEqual([t.work_time for t in times], [95, 140, 235])
        self.assertEqual([t.cleaning_time for t in times], [70, 35, 75])
        self.assertEqual(times[2].completion, {5: 95, 8: 160})

    def test_without_extension_combined_equals_original_score(self):
        values = evaluate_objectives(self.instance, self.solution)
        original = calculate_score(self.instance, self.solution)
        self.assertAlmostEqual(values.combined, original.score)
        self.assertAlmostEqual(values.combined, 0.9)
        self.assertAlmostEqual(values.scores["priority"], original.coverage)
        self.assertEqual(values.scores["delay"], 1.0)

    def test_hand_computed_values(self):
        values = evaluate_objectives(self.instance, self.solution, PARAMETERS)
        # cost = 3 * 100 + (95 + 140 + 235) = 770, worst = 3 * (100 + 300)
        self.assertAlmostEqual(values.raw["cost"], 770)
        self.assertAlmostEqual(values.scores["cost"], 1 - 770 / 1200)
        # co2 = cleaning 180 s * 1 + moving 290 s * 0.5, worst = 3 * 300 * 1
        self.assertAlmostEqual(values.raw["co2"], 325)
        self.assertAlmostEqual(values.scores["co2"], 1 - 325 / 900)
        # priority = (1000 + 3 * 400) / (1000 + 3 * 350 + 3 * 400)
        self.assertAlmostEqual(values.scores["priority"], 2200 / 3250)
        # balance = (235 - 95) / 300
        self.assertAlmostEqual(values.raw["balance"], 140)
        self.assertAlmostEqual(values.scores["balance"], 1 - 140 / 300)
        # delay: street 8 ends at 160 (60 late), street 2 at 65 (on time),
        # street 6 is not cleaned (300 - 200 = 100 late); worst = 200 + 200 + 100
        self.assertAlmostEqual(values.raw["delay"], 160)
        self.assertAlmostEqual(values.scores["delay"], 1 - 160 / 500)
        # preference and noise get no weight here, and no parameters: score 1
        self.assertEqual((values.scores["preference"], values.scores["noise"]), (1.0, 1.0))
        expected = sum(values.scores[name] for name in ("cost", "co2", "priority", "balance", "delay")) / 5
        self.assertAlmostEqual(values.combined, expected)
        self.assertAlmostEqual(values.combined, 0.5775, places=4)

    def test_preferred_times(self):
        values = evaluate_objectives(self.instance, self.solution, SOFT_PARAMETERS)
        # street 8 starts at 115 (15 s off, at most max(100, 200) = 200);
        # street 6 is not cleaned and counts with its largest distance, 200
        self.assertAlmostEqual(values.raw["preference"], 15 + 200)
        self.assertAlmostEqual(values.scores["preference"], 1 - 215 / 400)

    def test_noise_in_quiet_hours(self):
        values = evaluate_objectives(self.instance, self.solution, SOFT_PARAMETERS)
        # street 8 is cleaned 115-160 (45 s in [100, 200]), street 1 at 30-55 (0 s)
        self.assertAlmostEqual(values.raw["noise"], 45)
        self.assertAlmostEqual(values.scores["noise"], 1 - 45 / (45 + 25))

    def test_all_nine_objectives_combined(self):
        parameters = PARAMETERS | SOFT_PARAMETERS
        parameters["streets"] = PARAMETERS["streets"] | SOFT_PARAMETERS["streets"]
        parameters["streets"]["6"] = {"priority": 3, "due_time": 200, "preferred_time": 200}
        parameters["streets"]["8"] = {"priority": 3, "due_time": 100,
                                      "preferred_time": 100, "noise_sensitive": True}
        parameters["objective_weights"] = {name: 1 for name in
                                           ("cost", "co2", "priority", "balance", "delay", "preference", "noise")}
        values = evaluate_objectives(self.instance, self.solution, parameters)
        expected = (1 - 770 / 1200 + 1 - 325 / 900 + 2200 / 3250 + 1 - 140 / 300
                    + 1 - 160 / 500 + 1 - 215 / 400 + 1 - 45 / 70) / 7
        self.assertAlmostEqual(values.combined, expected)
        self.assertAlmostEqual(values.combined, 0.5296, places=4)

    def test_idle_vehicle_has_no_cost_but_counts_for_balance(self):
        self.solution.routes[1] = VehicleRoute(1, "M", 20, 0, [0])
        self.solution.routes[2].cleaned_street_ids = [2, 5, 8]
        values = evaluate_objectives(self.instance, self.solution, PARAMETERS)
        self.assertAlmostEqual(values.raw["cost"], 2 * 100 + 95 + 235)
        self.assertAlmostEqual(values.raw["balance"], 235)

    def test_earliest_cleaning_counts_when_two_vehicles_clean_a_street(self):
        # vehicle 2 takes a detour and ends street 2 at 20 + 25 + 35 = 80;
        # vehicle 3 also cleans it and ends it at 30 + 35 = 65
        self.solution.routes[1] = VehicleRoute(1, "M", 20, 0, [0, 3, 1, 2, 4, 5, 0], 155,
                                               [3, 1, 2, 5, 7, 9], [2])
        self.solution.routes[2].cleaned_street_ids = [2, 5, 8]
        values = evaluate_objectives(self.instance, self.solution,
                                     {"streets": {"2": {"due_time": 70}}})
        self.assertEqual(route_times(self.instance, self.solution.routes[1]).completion, {2: 80})
        self.assertAlmostEqual(values.raw["delay"], 0)

    def test_invalid_parameters_are_rejected(self):
        bad = [
            {"objective_weights": {"speed": 1}},
            {"objective_weights": {"cost": 0}},
            {"objective_weights": {"cost": -1}},
            {"streets": {"6": {"priority": "high"}}},
            {"streets": {"x": {"priority": 2}}},
            {"streets": {"6": {"due_time": 301}}},
            {"streets": {"6": {"preferred_time": 301}}},
            {"quiet_hours": [200, 100], "streets": {"6": {"noise_sensitive": True}}},
            {"vehicle_types": {"S": {"cost_per_hour": -5}}},
        ]
        for parameters in bad:
            with self.subTest(parameters=parameters):
                with self.assertRaises(ValueError):
                    evaluate_objectives(self.instance, self.solution, parameters)

    def test_invalid_solution_is_rejected(self):
        self.solution.routes[0].cleaned_street_ids = [0, 1]  # optional 4 dropped is fine
        self.solution.routes[1].cleaned_street_ids = []      # mandatory 2 not cleaned
        with self.assertRaises(ValueError):
            evaluate_objectives(self.instance, self.solution)


class EvaluateScriptTests(unittest.TestCase):
    def run_script(self, output: Path, *args: str) -> subprocess.CompletedProcess:
        command = [sys.executable, "-B", str(ROOT / "scripts/evaluate_extended.py"),
                   "--output", str(output), *args]
        return subprocess.run(command, capture_output=True, text=True)

    def read_rows(self, *args: str) -> list[dict]:
        with TemporaryDirectory() as directory:
            output = Path(directory) / "results.csv"
            result = self.run_script(output, "--algorithms", "greedy", *args)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            with open(output, encoding="utf-8") as source:
                return list(csv.DictReader(source))

    def test_default_parameters_keep_the_original_score(self):
        rows = self.read_rows("--default-parameters")
        self.assertEqual([row["instance"] for row in rows],
                         ["instance_A", "instance_B", "instance_C", "instance_D", "instance_E"])
        for row in rows:
            with self.subTest(instance=row["instance"]):
                self.assertEqual((row["status"], row["parameters"], row["feasible"]), ("valid", "default", "yes"))
                self.assertAlmostEqual(float(row["combined"]), float(row["original_score"]), places=4)
                self.assertEqual(row["final_score"], row["combined"])

    def test_extended_parameters_add_objectives_and_constraints(self):
        for row in self.read_rows():
            with self.subTest(instance=row["instance"]):
                self.assertEqual(row["parameters"], f"{row['instance']}.ext.json")
                violations = sum(int(row[f"{name}_violations"]) for name in ("time_window", "compatibility", "tank"))
                self.assertEqual(row["feasible"], "no" if violations else "yes")
                for name in ("preference_score", "noise_score"):
                    self.assertTrue(0 <= float(row[name]) <= 1)
                self.assertEqual(row["final_score"], "0.0000" if violations else row["combined"])

    def test_unknown_algorithm_reports_no_solutions(self):
        with TemporaryDirectory() as directory:
            output = Path(directory) / "results.csv"
            result = self.run_script(output, "--algorithms", "no_such_algorithm")
            self.assertEqual(result.returncode, 1)
            self.assertIn("No saved solutions found", result.stderr)
            self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
