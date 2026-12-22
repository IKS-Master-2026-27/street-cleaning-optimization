"""Recursive route construction. See docs/recursive.md."""

import sys
import threading

from .parser import Instance
from .scoring import calculate_score
from .search import SearchSpace
from .solver import Solution

_STACK_BYTES = 512 * 1024 * 1024


def _raise_recursion_limit(instance: Instance) -> None:
    needed = 10_000 + 4 * instance.num_streets
    if sys.getrecursionlimit() < needed:
        sys.setrecursionlimit(min(needed, 2_000_000))


def with_deep_stack(function, *args, **kwargs):
    """Run function in a thread with a large stack.

    One recursion level per cleaned street overflows the default C stack on
    the largest cities, which ends the process without a Python error.
    """
    outcome = {}

    def target():
        try:
            outcome["value"] = function(*args, **kwargs)
        except BaseException as exc:  # re-raised in the calling thread
            outcome["error"] = exc

    previous = threading.stack_size(_STACK_BYTES)
    try:
        thread = threading.Thread(target=target)
        thread.start()
        thread.join()
    finally:
        threading.stack_size(previous)
    if "error" in outcome:
        raise outcome["error"]
    return outcome["value"]


class UnassignedError(ValueError):
    """Some mandatory streets were left without a vehicle."""

    def __init__(self, street_ids: list) -> None:
        shown = f"{street_ids[:20]}{'...' if len(street_ids) > 20 else ''}"
        super().__init__(f"{len(street_ids)} mandatory streets could not be "
                         f"assigned: {shown}")
        self.street_ids = list(street_ids)


class OptionalSpace(SearchSpace):
    """SearchSpace that can also target the optional streets that raise the score.

    The plain SearchSpace only targets mandatory streets, so an optional street
    is cleaned only when a route happens to drive over it.
    """

    def __init__(self, instance: Instance, **options) -> None:
        super().__init__(instance, **options)
        self.targets_optional = False
        capacity = max(route.capacity for route in self.new_routes())
        self.optional_pending = {
            street.id for street in instance.streets
            if street.category == "O" and street.requirement <= capacity
            and self.model.gain(street, capacity) > 0.0}

    def open_optional(self) -> None:
        self.targets_optional = True
        self._exhausted.clear()

    def _accept(self, street, capacity, exclude) -> bool:
        if capacity < street.requirement:
            return False
        if street.id in self.cleaned or street.id in exclude:
            return False
        if street.category == "M":
            return True
        return (self.targets_optional and street.category == "O"
                and self.model.gain(street, capacity) > 0.0)

    def _clean(self, route, street, cleaned) -> float:
        self.optional_pending.discard(street.id)
        return super()._clean(route, street, cleaned)

    def rollback(self, route, token) -> None:
        for street_id in token.cleaned:
            if self.streets_by_id[street_id].category == "O":
                self.optional_pending.add(street_id)
        super().rollback(route, token)

    @property
    def pending(self) -> bool:
        return bool(self.mandatory_pending
                    or (self.targets_optional and self.optional_pending))


def _nearest(space: SearchSpace, route) -> list:
    return space.find_moves(route, width=1)


def _extend(space: SearchSpace, route, candidates) -> float:
    for move in candidates(space, route):
        token = space.commit(route, move)
        if token.gain <= 0.0 and not token.forced:
            # The move pays nothing. Undo it before going deeper: rolling back
            # later would also cut off the moves committed after it.
            space.rollback(route, token)
            continue
        return token.gain + _extend(space, route, candidates)
    return 0.0


def _assign_first(space: SearchSpace, order, street_ids) -> None:
    """Send the cheapest vehicle straight to each of these mandatory streets."""
    for street_id in street_ids:
        if street_id not in space.mandatory_pending:
            continue
        others = frozenset(space.mandatory_pending - {street_id})
        best = None
        seen = set()
        for route in order:
            state = (route.current_junction, route.capacity, route.total_time)
            if state in seen:       # e.g. identical vehicles still at the depot
                continue
            seen.add(state)
            for move in space.probe(route.current_junction, route.capacity,
                                    route.total_time, 1, exclude=others):
                key = (move.time, route.capacity, route.vehicle_id)
                if move.street.id == street_id and (best is None or key < best[0]):
                    best = (key, route, move)
        if best is not None:
            space.commit(best[1], best[2])


def build_solution(space: SearchSpace, candidates, routes=None,
                   optional_first: bool = False, first=()) -> Solution:
    """Build every route recursively.

    With an OptionalSpace the routes also go after the optional streets that
    raise the score: together with the mandatory ones (optional_first) or in a
    second pass, once every mandatory street is cleaned. The mandatory streets
    in `first` are assigned before anything else.
    """
    routes = space.new_routes() if routes is None else routes
    order = sorted(routes, key=lambda route: (route.capacity, route.vehicle_id))
    optional = isinstance(space, OptionalSpace)
    _assign_first(space, order, first)
    if optional and optional_first:
        space.open_optional()

    def pending() -> bool:
        return space.pending if optional else bool(space.mandatory_pending)

    for route in order:
        _extend(space, route, candidates)
        if not pending():
            break
    if space.mandatory_pending:
        failures = space.repair_mandatory(order)
        if failures:
            raise UnassignedError(failures)
    if optional and not optional_first:
        space.open_optional()
        for route in order:
            if not space.pending:
                break
            _extend(space, route, candidates)

    for route in routes:
        space.close(route)
    space.sweep_traversed(order)
    return Solution(routes)


MAX_RETRY_STREETS = 20


def build_with_retries(make_space, candidates, optional_first: bool = False,
                       retries: int = 8) -> Solution:
    """Build a solution; after a failure, start again with the mandatory streets
    that were left over assigned first.

    Only a handful of leftover streets is worth a retry: many of them mean the
    construction itself does not fit, and each retry rebuilds everything.
    """
    first: list = []
    while True:
        try:
            return build_solution(make_space(), candidates,
                                  optional_first=optional_first, first=first)
        except UnassignedError as exc:
            if retries <= 0 or len(exc.street_ids) + len(first) > MAX_RETRY_STREETS:
                raise
            retries -= 1
            first = exc.street_ids + first


def best_of(instance: Instance, builders) -> Solution:
    """Run each builder and keep the valid solution with the highest score."""
    best = None
    failures = []
    for label, builder in builders:
        try:
            solution = builder()
            score = calculate_score(instance, solution).score
        except ValueError as exc:
            failures.append(f"{label}: {exc}")
            continue
        if best is None or score > best[0]:
            best = (score, solution)
    if best is None:
        raise ValueError("no valid solution: " + "; ".join(failures))
    return best[1]


def _solve(instance: Instance, probe_radius: int | None) -> Solution:
    def build(candidates, optional_first: bool) -> Solution:
        return build_with_retries(
            lambda: OptionalSpace(instance, probe_radius=probe_radius),
            candidates, optional_first)

    return best_of(instance, [
        ("optional streets after the mandatory ones", lambda: build(_nearest, False)),
        ("optional streets with the mandatory ones", lambda: build(_nearest, True)),
    ])


def solve(instance: Instance, probe_radius: int | None = None,
          **_ignored) -> Solution:
    _raise_recursion_limit(instance)
    return with_deep_stack(_solve, instance, probe_radius)
