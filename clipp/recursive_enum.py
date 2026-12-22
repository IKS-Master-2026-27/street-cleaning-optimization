"""Recursive route construction with enumeration. See docs/recursive.md."""

from functools import partial

from .parser import Instance
from .recursive import (OptionalSpace, _raise_recursion_limit, best_of,
                        build_with_retries, with_deep_stack)
from .search import SearchSpace
from .solver import Solution


def ladder(instance: Instance, width: int | None = None,
           lookahead: int | None = None) -> list:
    if width is not None or lookahead is not None:
        return [(max(1, width or 1), max(1, lookahead or 1))]
    streets = instance.num_streets
    if streets <= 1_500:
        return [(1, 1), (3, 2), (5, 3)]
    if streets <= 60_000:
        return [(1, 1), (3, 2)]
    return [(1, 1), (3, 1)]


def _lookahead(space: SearchSpace, junction: int, capacity: int, elapsed: int,
               width: int, depth: int, exclude) -> tuple:
    if depth <= 0:
        return 0.0, 0
    best = (0.0, 0)
    best_density = 0.0
    for move in space.probe(junction, capacity, elapsed, width, exclude):
        sub_value, sub_time = _lookahead(
            space, move.exit, capacity, elapsed + move.time,
            width, depth - 1, exclude | {move.street.id})
        value = move.value + sub_value
        total = move.time + sub_time
        density = value / total if total else 0.0
        if density > best_density:
            best_density, best = density, (value, total)
    return best


def _enumerated(space: SearchSpace, route, width: int, lookahead: int) -> list:
    moves = space.find_moves(route, width=width)
    if len(moves) <= 1:
        return moves
    ranked = []
    for move in moves:
        sub_value, sub_time = _lookahead(
            space, move.exit, route.capacity, route.total_time + move.time,
            width, lookahead - 1, frozenset([move.street.id]))
        value = move.value + sub_value
        total = move.time + sub_time
        density = value / total if total else 0.0
        ranked.append((-density, move.order_key(), move))
    ranked.sort(key=lambda item: (item[0], item[1]))
    return [item[2] for item in ranked]


def _solve(instance: Instance, width, lookahead, probe_radius) -> Solution:
    def build(enumerated_width: int, depth: int, optional_first: bool) -> Solution:
        candidates = partial(_enumerated, width=enumerated_width, lookahead=depth)
        # Width 1 is the plain recursion and keeps its retries. A retry with
        # look-ahead repeats a whole enumeration, so only small instances get them.
        if enumerated_width == 1:
            retries = 8
        else:
            retries = 2 if instance.num_streets <= 1_500 else 0
        return build_with_retries(
            lambda: OptionalSpace(instance, probe_radius=probe_radius),
            candidates, optional_first, retries=retries)

    builders = []
    for enumerated_width, depth in ladder(instance, width, lookahead):
        for optional_first in (False, True):
            label = (f"width={enumerated_width} lookahead={depth} "
                     f"optional_first={optional_first}")
            builders.append((label, partial(build, enumerated_width, depth,
                                            optional_first)))
    return best_of(instance, builders)


def solve(instance: Instance, width: int | None = None,
          lookahead: int | None = None, probe_radius: int | None = None,
          **_ignored) -> Solution:
    _raise_recursion_limit(instance)
    return with_deep_stack(_solve, instance, width, lookahead, probe_radius)
