"""Tests for the recursive solvers (clipp/recursive.py, clipp/recursive_enum.py)."""

from pathlib import Path
import unittest

from clipp import recursive, recursive_enum
from clipp.parser import Instance, Street, parse_instance
from clipp.scoring import calculate_score
from clipp.search import SearchSpace
from clipp.validator import validate_solution

ROOT = Path(__file__).resolve().parents[1]
PRESHEVA = ROOT / "data/input/hardened_instances/Presheva/instance.txt"


def line(max_time: int) -> Instance:
    """Depot 0 - 1 - 2 - 3, plus an optional side street 1 - 4 worth cleaning."""
    streets = [
        Street(0, 0, 1, 2, 10, 100, "M", 30),
        Street(1, 1, 2, 2, 10, 100, "M", 30),
        Street(2, 2, 3, 2, 10, 100, "M", 30),
        Street(3, 1, 4, 2, 10, 100, "O", 30),
    ]
    return Instance(5, 4, max_time, 1, 0, 0.4, streets, ["L"])


def cleaned(solution) -> set:
    return {sid for route in solution.routes for sid in route.cleaned_street_ids}


class RecursiveTests(unittest.TestCase):
    def test_goes_after_an_optional_street_off_the_route(self):
        instance = line(max_time=200)
        for solver in (recursive, recursive_enum):
            solution = solver.solve(instance)
            self.assertEqual(validate_solution(instance, solution), [])
            self.assertEqual(cleaned(solution), {0, 1, 2, 3})

    def test_mandatory_streets_come_before_the_optional_one(self):
        # 60 s covers the mandatory streets and back; the side street needs 20 more.
        instance = line(max_time=70)
        solution = recursive.solve(instance)
        self.assertEqual(validate_solution(instance, solution), [])
        self.assertEqual(cleaned(solution), {0, 1, 2})

    def test_plain_search_space_is_unchanged(self):
        # Other solvers build on SearchSpace; it still targets mandatory streets only.
        instance = line(max_time=200)
        space = SearchSpace(instance)
        solution = recursive.build_solution(space, recursive._nearest)
        self.assertEqual(validate_solution(instance, solution), [])

    def test_reaches_the_highest_score_on_hardened_presheva(self):
        instance = parse_instance(PRESHEVA)
        wanted = {s.id for s in instance.streets
                  if s.category == "M" or (s.category == "O" and s.requirement == 30)}
        solution = recursive.solve(instance)
        self.assertEqual(validate_solution(instance, solution), [])
        self.assertEqual(cleaned(solution), wanted)

    def test_enumeration_is_not_worse_than_plain_recursion(self):
        instance = parse_instance(PRESHEVA)
        plain = calculate_score(instance, recursive.solve(instance)).score
        enumerated = calculate_score(instance, recursive_enum.solve(instance)).score
        self.assertGreaterEqual(enumerated + 1e-12, plain)

    def test_deterministic(self):
        instance = parse_instance(PRESHEVA)
        first = recursive.solve(instance)
        second = recursive.solve(instance)
        self.assertEqual([r.junctions for r in first.routes],
                         [r.junctions for r in second.routes])


if __name__ == "__main__":
    unittest.main()
