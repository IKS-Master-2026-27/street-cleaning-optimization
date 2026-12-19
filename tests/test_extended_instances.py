"""Tests for the extended instance format, its checks and the generator."""

import copy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from clipp.extended.instance_check import check_extended_instance
from clipp.extended.model import (
    check_parameters, load_extended_parameters, save_extended_parameters, street_parameters,
)
from clipp.parser import parse_instance
from tests.test_extended_objectives import example_instance

ROOT = Path(__file__).resolve().parents[1]

VALID = {
    "base_instance": "example",
    "seed": 1,
    "vehicle_types": {"L": {"tank_liters": 100, "min_street_width": 3.5}},
    "refill_nodes": [0, 4],
    "quiet_hours": [90, 210],
    "streets": {
        "2": {"priority": 2, "due_time": 100, "time_window": [0, 120]},
        "6": {"preferred_time": 150, "noise_sensitive": True, "width": 3.0},
    },
    "objective_weights": {"coverage": 1, "cost": 1, "preference": 0.05, "noise": 0.1},
}


def load_generator():
    spec = importlib.util.spec_from_file_location(
        "make_extended_instances", ROOT / "scripts/make_extended_instances.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ParameterFormatTests(unittest.TestCase):
    def test_valid_parameters_round_trip(self):
        self.assertEqual(check_parameters(VALID), [])
        with TemporaryDirectory() as directory:
            path = Path(directory) / "example.ext.json"
            save_extended_parameters(VALID, path)
            self.assertEqual(load_extended_parameters(path), VALID)
        self.assertEqual(sorted(street_parameters(VALID)), [2, 6])

    def test_format_errors(self):
        cases = {
            "unknown key 'colour'": {"colour": "red"},
            "vehicle_types: invalid entry 'XL'": {"vehicle_types": {"XL": {}}},
            "vehicle_types.S.tank_liters": {"vehicle_types": {"S": {"tank_liters": -1}}},
            "refill_nodes": {"refill_nodes": [0, "a"]},
            "quiet_hours": {"quiet_hours": [200, 100]},
            "streets: invalid entry 'x'": {"streets": {"x": {}}},
            "streets.3.time_window": {"streets": {"3": {"time_window": [5]}}},
            "streets.3.noise_sensitive": {"streets": {"3": {"noise_sensitive": 1}}},
            "streets.3: unknown key 'colour'": {"streets": {"3": {"colour": 1}}},
            "objective_weights: unknown key 'speed'": {"objective_weights": {"speed": 1}},
            "penalty_weights is no longer used": {"penalty_weights": {"noise": 0.1}},
        }
        for message, parameters in cases.items():
            with self.subTest(message=message):
                errors = check_parameters(parameters)
                self.assertTrue(any(message in error for error in errors), errors)

    def test_invalid_json_file(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "broken.ext.json"
            path.write_text("{", encoding="utf-8")
            with self.assertRaises(ValueError):
                load_extended_parameters(path)
            path.write_text(json.dumps({"streets": {"1": {"priority": -2}}}), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_extended_parameters(path)


class InstanceCheckTests(unittest.TestCase):
    def setUp(self):
        self.instance = example_instance()  # T = 300, depot 0, vehicles S M L

    def errors(self, change) -> list[str]:
        parameters = copy.deepcopy(VALID)
        change(parameters)
        return check_extended_instance(self.instance, parameters)

    def test_valid_extension(self):
        self.assertEqual(check_extended_instance(self.instance, VALID), [])

    def test_indices_and_times_outside_the_instance(self):
        self.assertIn("refill node 9 does not exist",
                      self.errors(lambda p: p["refill_nodes"].append(9)))
        self.assertIn("street 10 does not exist",
                      self.errors(lambda p: p["streets"].update({"10": {"priority": 1}})))
        self.assertIn("street 2: due_time 400 is after T (300)",
                      self.errors(lambda p: p["streets"]["2"].update({"due_time": 400})))
        self.assertIn("quiet_hours end after T (300)",
                      self.errors(lambda p: p.update({"quiet_hours": [100, 301]})))

    def test_time_window_that_cannot_be_met(self):
        # street 5 (2-4, 30 s): the fastest way is 0-5-4 (45 s), then 4->2, ending at 75 s
        errors = self.errors(lambda p: p["streets"].update({"5": {"time_window": [0, 74]}}))
        self.assertTrue(any("street 5: cannot be cleaned inside its time window" in e for e in errors), errors)
        self.assertTrue(any("mandatory street 5 cannot be cleaned by the fleet" in e for e in errors), errors)
        self.assertEqual(self.errors(lambda p: p["streets"].update({"5": {"time_window": [0, 75]}})), [])

    def test_mandatory_street_too_narrow_or_too_long_for_the_tank(self):
        # street 5 needs requirement 30: only the L truck can clean it
        narrow = self.errors(lambda p: p["streets"].update({"5": {"width": 3.0}}))
        self.assertTrue(any("mandatory street 5" in e and "L: too narrow" in e for e in narrow), narrow)
        # 30 L/km * 0.25 km = 7.5 L does not fit in a 5 L tank
        small = self.errors(lambda p: p["vehicle_types"]["L"].update({"tank_liters": 5}))
        self.assertTrue(any("mandatory street 5" in e and "L: tank too small" in e for e in small), small)


class GeneratorTests(unittest.TestCase):
    def test_same_seed_gives_same_valid_parameters(self):
        generator = load_generator()
        path = ROOT / "data/input/hardened_instances/synthetic/instance_B.txt"
        instance = parse_instance(path)
        first = generator.generate(instance, "instance_B", 7, 0.1)
        self.assertEqual(first, generator.generate(instance, "instance_B", 7, 0.1))
        self.assertNotEqual(first, generator.generate(instance, "instance_B", 8, 0.1))
        self.assertEqual(check_parameters(first), [])
        self.assertIn(instance.depot, first["refill_nodes"])

    def test_saved_test_instances_are_valid(self):
        command = [sys.executable, "-B", str(ROOT / "scripts/make_extended_instances.py"), "--check-only"]
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stdout.count("OK"), 11)


if __name__ == "__main__":
    unittest.main()
