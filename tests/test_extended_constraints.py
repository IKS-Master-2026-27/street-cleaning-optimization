"""Tests for the hard constraints and soft penalties of the extended problem.

The instance and solution are the example of the CLIPP problem definition
(see tests/test_extended_objectives.py). Its routes, with the time each
street is entered and left:

    vehicle 0 (S): s0 0-30 clean, s1 30-55 clean, s4 55-70 clean, s9 70-95
    vehicle 1 (M): s0 0-30, s2 30-65 clean, s5 65-95, s7 95-115, s9 115-140
    vehicle 2 (L): s0 0-30, s2 30-65, s5 65-95 clean, s7 95-115,
                   s8 115-160 clean, s5 160-190, s7 190-210, s9 210-235
"""

from pathlib import Path
import unittest

from clipp.extended.constraints import check_constraints
from clipp.extended.model import load_extended_parameters
from clipp.extended.simulate import replay_route
from clipp.route_report import load_saved_routes
from tests.test_extended_objectives import example_instance, example_solution

ROOT = Path(__file__).resolve().parents[1]


class ExtendedConstraintTests(unittest.TestCase):
    def setUp(self):
        self.instance = example_instance()
        self.solution = example_solution()

    def check(self, parameters):
        return check_constraints(self.instance, self.solution, parameters)

    def test_replay_times_and_water(self):
        replay = replay_route(self.instance, self.solution.routes[2], {
            "vehicle_types": {"L": {"tank_liters": 15}}})
        self.assertEqual([(s.street_id, s.start, s.end, s.cleaned) for s in replay.steps[2:5]],
                         [(5, 65, 95, True), (7, 95, 115, False), (8, 115, 160, True)])
        # 30 L/km: street 5 (250 m) needs 7.5 L, street 8 (400 m) needs 12 L
        self.assertEqual([s.water_needed for s in replay.steps if s.cleaned], [7.5, 12.0])
        self.assertEqual([s.street_id for s in replay.shortfalls], [8])

    def test_no_parameters_no_violations(self):
        report = self.check({})
        self.assertTrue(report.feasible)
        self.assertEqual(report.violation_counts, {"time_window": 0, "compatibility": 0, "tank": 0})
        self.assertEqual(report.penalties, {"preference": 0.0, "noise": 0.0})

    def test_time_windows(self):
        report = self.check({"streets": {
            "2": {"time_window": [0, 65]},    # cleaned 30-65: inside
            "5": {"time_window": [70, 300]},  # cleaned 65-95: starts too early
            "8": {"time_window": [0, 150]},   # cleaned 115-160: ends too late
            "6": {"time_window": [0, 10]},    # not cleaned: no violation
        }})
        self.assertFalse(report.feasible)
        self.assertEqual(report.violations["time_window"], [
            "Vehicle 2 (L): street 5 cleaned 65-95 s, window [70, 300]",
            "Vehicle 2 (L): street 8 cleaned 115-160 s, window [0, 150]",
        ])

    def test_vehicle_street_compatibility_counts_every_traversal(self):
        parameters = {"vehicle_types": {"M": {"min_street_width": 3.0}, "L": {"min_street_width": 3.5}},
                      "streets": {"7": {"width": 3.0}}}
        report = self.check(parameters)
        # street 7 is driven once by M (fits) and twice by L (too wide)
        self.assertEqual(report.violation_counts["compatibility"], 2)
        self.assertIn("Vehicle 2 (L): street 7 is 3.0 m wide, needs 3.5 m", report.violations["compatibility"])
        parameters["vehicle_types"]["M"]["min_street_width"] = 3.2
        self.assertEqual(self.check(parameters).violation_counts["compatibility"], 3)

    def test_tank_and_refill_nodes(self):
        parameters = {"vehicle_types": {"L": {"tank_liters": 15}}, "refill_nodes": [0]}
        report = self.check(parameters)
        self.assertEqual(report.violations["tank"], ["Vehicle 2 (L): street 8 needs 12 L, 7.5 L left"])
        # refilling at junction 4 (after street 5, before street 8) fixes it
        parameters["refill_nodes"] = [0, 4]
        self.assertTrue(self.check(parameters).feasible)

    def test_preference_penalty(self):
        report = self.check({"streets": {"8": {"preferred_time": 100}, "6": {"preferred_time": 200}}})
        # street 8 starts at 115 (15 s off, at most 200); street 6 is not cleaned (200 of 200)
        self.assertAlmostEqual(report.penalties["preference"], (15 + 200) / (200 + 200))
        self.assertTrue(report.feasible)

    def test_noise_penalty(self):
        report = self.check({"quiet_hours": [100, 200],
                             "streets": {"8": {"noise_sensitive": True}, "1": {"noise_sensitive": True}}})
        # street 8 is cleaned 115-160 (45 s in quiet hours), street 1 at 30-55 (0 s)
        self.assertAlmostEqual(report.penalties["noise"], 45 / (45 + 25))

    def test_generated_instance_with_saved_solution(self):
        instance, solution = load_saved_routes(
            ROOT / "data/input/hardened_instances/synthetic/instance_A.txt",
            ROOT / "data/output/hardened_instances/synthetic/greedy/instance_A_solution.txt")
        parameters = load_extended_parameters(ROOT / "data/input/extended_instances/hardened/instance_A.ext.json")
        report = check_constraints(instance, solution, parameters)
        self.assertEqual(set(report.violation_counts), {"time_window", "compatibility", "tank"})
        for value in report.penalties.values():
            self.assertGreaterEqual(value, 0.0)
            self.assertLessEqual(value, 1.0)


if __name__ == "__main__":
    unittest.main()
