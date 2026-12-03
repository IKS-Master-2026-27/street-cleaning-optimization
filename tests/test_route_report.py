from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from clipp.parser import Instance, Street
from clipp.route_report import format_route_report
from clipp.solver import Solution, VehicleRoute


ROOT = Path(__file__).resolve().parents[1]


class RouteReportTests(unittest.TestCase):
    def test_repeated_streets_fleet_coverage_and_depot_status(self):
        instance = Instance(3, 3, 20, 3, 0, 1.0, [
            Street(0, 0, 1, 2, 6, 100, "M", 10),
            Street(1, 1, 2, 2, 4, 40, "O", 10),
            Street(2, 2, 0, 1, 9, 70, "C", 0),
        ], ["S", "S", "S"])
        solution = Solution([
            VehicleRoute(0, "S", 10, 0, [0, 1, 0, 1, 2, 0], 31, [0, 0, 0, 1, 2], [0, 1, 1]),
            VehicleRoute(1, "S", 10, 1, [0, 1], 6, [0], [0]),
            VehicleRoute(2, "S", 10, 0, [0]),
        ])

        report = format_route_report(instance, solution)

        self.assertIn("Fleet distance 510 m | Work 37 s | Cleaning 16 s | Movement without cleaning 21 s", report)
        self.assertIn("Unique streets cleaned | Mandatory 1/1 | Optional 1/1", report)
        self.assertIn("Distance 410 m | Work 31/20 s (over limit)", report)
        self.assertIn("Cleaning 10 s | Movement without cleaning 21 s", report)
        self.assertIn("Mandatory cleaned (1) | 0", report)
        self.assertIn("Optional cleaned (1) | 1", report)
        self.assertIn("returned at 31 s | After last inferred cleaning 70 m, 9 s", report)
        self.assertIn("0 -> 1 | did not return to depot", report)
        self.assertIn("0 -> 0 | idle at depot", report)

    def test_saved_solution_and_invalid_step_count(self):
        with TemporaryDirectory() as directory:
            instance = Path(directory) / "instance.txt"
            solution = Path(directory) / "solution.txt"
            instance.write_text("2 1 30 2 0 1\n0 1 2 6 100 M 10\nS S\n", encoding="utf-8")
            solution.write_text("2\n2\n0 1 0\n0\n0\n0\n\n", encoding="utf-8")
            command = [sys.executable, str(ROOT / "scripts/report_solution.py"), str(instance), str(solution)]

            result = subprocess.run(command, capture_output=True, text=True, check=True)
            self.assertIn("Cleaning 6 s | Movement without cleaning 6 s", result.stdout)
            self.assertIn("idle at depot", result.stdout)

            solution.write_text("2\n3\n0 1 0\n0\n0\n0\n\n", encoding="utf-8")
            result = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(result.returncode, 1)
            self.assertIn("3 steps but 3 junctions", result.stderr)
            self.assertEqual(result.stdout, "")

    def test_saved_solution_rejects_ambiguous_traversal(self):
        with TemporaryDirectory() as directory:
            instance = Path(directory) / "instance.txt"
            solution = Path(directory) / "solution.txt"
            instance.write_text("2 2 30 1 0 1\n0 1 2 6 100 M 10\n0 1 1 8 120 C 0\nS\n", encoding="utf-8")
            solution.write_text("1\n2\n0 1 0\n0\n", encoding="utf-8")
            command = [sys.executable, str(ROOT / "scripts/report_solution.py"), str(instance), str(solution)]
            result = subprocess.run(command, capture_output=True, text=True)

            self.assertEqual(result.returncode, 1)
            self.assertIn("multiple streets for move 0->1", result.stderr)
            self.assertEqual(result.stdout, "")
