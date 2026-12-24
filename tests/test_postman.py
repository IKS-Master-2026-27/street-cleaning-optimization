"""Tests for the postman solver (clipp/postman.py)."""

from pathlib import Path
import unittest

from clipp import postman
from clipp.parser import Instance, Street, parse_instance
from clipp.scoring import calculate_score
from clipp.validator import validate_solution

ROOT = Path(__file__).resolve().parents[1]


def grid(size: int, max_time: int, vehicles: int, one_way_rows: bool = False) -> Instance:
    """size x size junctions; row streets mandatory, column streets optional."""
    streets = []

    def add(a, b, direction, category, requirement):
        streets.append(Street(len(streets), a, b, direction, 10, 100, category, requirement))

    for row in range(size):
        for column in range(size):
            node = row * size + column
            if column + 1 < size:
                if one_way_rows and row % 2:
                    add(node + 1, node, 1, "M", 30)
                else:
                    add(node, node + 1, 1 if one_way_rows else 2, "M", 30)
            if row + 1 < size:
                # Requirement 30 raises the score with an L vehicle, 10 lowers it.
                add(node, node + size, 2, "O", 30 if column % 2 == 0 else 10)
    return Instance(size * size, len(streets), max_time, vehicles, 0, 0.4,
                    streets, ["L"] * vehicles)


def cleaned(solution) -> set:
    return {sid for route in solution.routes for sid in route.cleaned_street_ids}


class PostmanTests(unittest.TestCase):
    def test_cleans_every_street_that_raises_the_score(self):
        instance = grid(6, max_time=2000, vehicles=2)
        solution = postman.solve(instance)
        self.assertEqual(validate_solution(instance, solution), [])
        wanted = {s.id for s in instance.streets
                  if s.category == "M" or s.requirement == 30}
        self.assertEqual(cleaned(solution), wanted)

    def test_one_way_streets_are_driven_in_their_direction(self):
        instance = grid(6, max_time=3000, vehicles=2, one_way_rows=True)
        solution = postman.solve(instance)
        self.assertEqual(validate_solution(instance, solution), [])
        mandatory = {s.id for s in instance.streets if s.category == "M"}
        self.assertTrue(mandatory <= cleaned(solution))

    def test_drops_optional_streets_when_time_is_short(self):
        roomy = grid(6, max_time=2000, vehicles=2)
        tight = grid(6, max_time=260, vehicles=2)
        solution = postman.solve(tight)
        self.assertEqual(validate_solution(tight, solution), [])
        mandatory = {s.id for s in tight.streets if s.category == "M"}
        self.assertTrue(mandatory <= cleaned(solution))
        self.assertLess(len(cleaned(solution)), len(cleaned(postman.solve(roomy))))

    def test_every_route_respects_the_time_limit(self):
        instance = grid(8, max_time=450, vehicles=6)
        solution = postman.solve(instance)
        self.assertEqual(validate_solution(instance, solution), [])
        self.assertTrue(all(r.total_time <= instance.max_time for r in solution.routes))
        self.assertGreater(sum(1 for r in solution.routes if r.street_ids), 1)

    def test_deterministic(self):
        instance = grid(7, max_time=600, vehicles=4)
        first = postman.solve(instance)
        second = postman.solve(instance)
        self.assertEqual([r.junctions for r in first.routes],
                         [r.junctions for r in second.routes])

    def test_reaches_the_highest_score_on_hardened_presheva(self):
        instance = parse_instance(ROOT / "data/input/hardened_instances/Presheva/instance.txt")
        solution = postman.solve(instance)
        self.assertEqual(validate_solution(instance, solution), [])
        wanted = {s.id for s in instance.streets
                  if s.category == "M" or (s.category == "O" and s.requirement == 30)}
        self.assertEqual(cleaned(solution), wanted)

    def test_mixed_fleet_cleans_each_street_with_the_matching_vehicle(self):
        instance = grid(6, max_time=2000, vehicles=3)
        instance.vehicle_types = ["S", "M", "L"]
        for street in instance.streets:
            street.requirement = (10, 20, 30)[street.id % 3]
        solution = postman.solve(instance)
        self.assertEqual(validate_solution(instance, solution), [])
        streets = {s.id: s for s in instance.streets}
        for route in solution.routes:
            for sid in route.cleaned_street_ids:
                self.assertEqual(streets[sid].requirement, route.capacity)
        self.assertEqual(len(cleaned(solution)), len(instance.streets))
        self.assertAlmostEqual(calculate_score(instance, solution).score, 1.0)

    def test_reports_when_the_mandatory_streets_do_not_fit(self):
        instance = grid(6, max_time=200, vehicles=2)
        with self.assertRaises(postman.PostmanError):
            postman.Postman(instance).solve()


if __name__ == "__main__":
    unittest.main()
