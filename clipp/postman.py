"""Postman solver: one Euler tour over the required streets, cut into routes.

See docs/postman.md.
"""

import copy
import random
from heapq import heappop, heappush

from .parser import Instance
from .solver import VEHICLE_CAPACITIES, Solution, VehicleRoute

INF = float("inf")


class PostmanError(ValueError):
    pass


# --------------------------------------------------------------- shortest paths

def _tree(adjacency, source, count):
    """Dijkstra from source: distances and (previous node, street) per node."""
    dist = [INF] * count
    prev = [None] * count
    dist[source] = 0
    heap = [(0, source)]
    while heap:
        d, x = heappop(heap)
        if d != dist[x]:
            continue
        for y, t, sid in adjacency[x]:
            nd = d + t
            if nd < dist[y]:
                dist[y] = nd
                prev[y] = (x, sid)
                heappush(heap, (nd, y))
    return dist, prev


def _nearest(adjacency, source, is_target, wanted):
    """The `wanted` nearest target nodes from source, as (distance, node)."""
    dist = {source: 0}
    heap = [(0, source)]
    found = []
    while heap:
        d, x = heappop(heap)
        if d != dist[x]:
            continue
        if x != source and is_target(x):
            found.append((d, x))
            if len(found) >= wanted:
                break
        for y, t, _ in adjacency[x]:
            nd = d + t
            if nd < dist.get(y, INF):
                dist[y] = nd
                heappush(heap, (nd, y))
    return found


def _path(adjacency, source, target):
    """Shortest path source -> target as a list of (from, to, street)."""
    if source == target:
        return []
    dist = {source: 0}
    prev = {}
    heap = [(0, source)]
    while heap:
        d, x = heappop(heap)
        if d != dist[x]:
            continue
        if x == target:
            steps = []
            while x != source:
                p, sid = prev[x]
                steps.append((p, x, sid))
                x = p
            steps.reverse()
            return steps
        for y, t, sid in adjacency[x]:
            nd = d + t
            if nd < dist.get(y, INF):
                dist[y] = nd
                prev[y] = (x, sid)
                heappush(heap, (nd, y))
    return None


# ------------------------------------------------------------------- matching

def _match(adjacency, supply, demand, neighbours):
    """Greedy pairing of supply units with demand units by shortest distance.

    supply/demand map node -> units. With supply is demand (same dict) the
    pairing is a matching inside one set. Returns a list of (from, to).
    """
    same = supply is demand
    pairs = []
    candidates = []
    for u in supply:
        for d, v in _nearest(adjacency, u, lambda x: x in demand, neighbours):
            candidates.append((d, u, v))
    candidates.sort()
    for d, u, v in candidates:
        while supply.get(u, 0) > 0 and demand.get(v, 0) > 0 and (not same or u != v):
            supply[u] -= 1
            demand[v] -= 1
            pairs.append((u, v))
        if supply.get(u) == 0:
            del supply[u]
        if demand.get(v) == 0:
            del demand[v]
    for u in sorted(supply):
        while supply.get(u, 0) > 0:
            found = _nearest(adjacency, u, lambda x: x in demand and demand[x] > 0, 1)
            if not found:
                break
            v = found[0][1]
            supply[u] -= 1
            demand[v] -= 1
            if demand[v] == 0:
                del demand[v]
            pairs.append((u, v))
        if supply.get(u) == 0:
            del supply[u]
    return pairs


# ---------------------------------------------------------------------- solver

class Postman:
    def __init__(self, instance: Instance) -> None:
        self.instance = instance
        n = instance.num_junctions
        self.n = n
        self.depot = instance.depot
        self.time = [s.time for s in instance.streets]
        self.forward = [[] for _ in range(n)]     # legal moves
        self.backward = [[] for _ in range(n)]    # reversed, for distances to depot
        self.two_way = [[] for _ in range(n)]     # two-way streets only
        for s in instance.streets:
            self.forward[s.a].append((s.b, s.time, s.id))
            self.backward[s.b].append((s.a, s.time, s.id))
            if s.direction == 2:
                self.forward[s.b].append((s.a, s.time, s.id))
                self.backward[s.a].append((s.b, s.time, s.id))
                self.two_way[s.a].append((s.b, s.time, s.id))
                self.two_way[s.b].append((s.a, s.time, s.id))
        self.from_depot, self.prev_out = _tree(self.forward, self.depot, n)
        self.to_depot, self.prev_home = _tree(self.backward, self.depot, n)
        self.capacity = max(VEHICLE_CAPACITIES[t] for t in instance.vehicle_types)
        self.vehicles = [i for i, t in enumerate(instance.vehicle_types)
                         if VEHICLE_CAPACITIES[t] == self.capacity]
        self.only = None    # mixed fleet: the street ids given to this vehicle type
        eligible = [s for s in instance.streets if s.category in "MO"]
        self._norm = (sum(s.length for s in eligible),
                      sum((30 - s.requirement) * s.length / 1000 for s in eligible))

    # -- which streets to clean ------------------------------------------------

    def gain(self, street) -> float:
        l_max, w_max = self._norm
        alpha = self.instance.water_waste_penalty
        value = alpha * street.length / l_max if l_max else 0.0
        if w_max > 0:
            waste = (self.capacity - street.requirement) * street.length / 1000
            value -= (1 - alpha) * waste / w_max
        return value

    def servable(self, street) -> bool:
        limit = self.instance.max_time
        if self.from_depot[street.a] + street.time + self.to_depot[street.b] <= limit:
            return True
        return (street.direction == 2 and
                self.from_depot[street.b] + street.time + self.to_depot[street.a] <= limit)

    def required(self, with_optional: bool = True) -> list:
        chosen = []
        for s in self.instance.streets:
            if self.only is not None and s.id not in self.only:
                continue
            if s.category == "M":
                if not self.servable(s):
                    raise PostmanError(f"mandatory street {s.id} cannot be served within T")
                chosen.append(s)
            elif (with_optional and s.category == "O" and s.requirement <= self.capacity
                  and self.gain(s) > 0 and self.servable(s)):
                chosen.append(s)
        return chosen

    # -- Euler tour -------------------------------------------------------------

    def tour(self, streets, neighbours: int = 4, rng=None) -> list:
        """Closed walk from the depot serving every given street once.

        Returns arcs (from, to, street, serves).
        """
        n = self.n
        # 1. Two-way streets: make every junction even by pairing odd junctions.
        edges = []                                   # (a, b, street, serves)
        degree = {}
        for s in streets:
            if s.direction == 2 and s.a != s.b:
                edges.append((s.a, s.b, s.id, True))
                degree[s.a] = degree.get(s.a, 0) + 1
                degree[s.b] = degree.get(s.b, 0) + 1
        odd = {v: 1 for v, d in degree.items() if d % 2}
        for u, v in _match(self.two_way, odd, odd, neighbours):
            for a, b, sid in _path(self.two_way, u, v):
                edges.append((a, b, sid, False))
        # 2. Orient the even graph along closed walks: in-degree = out-degree.
        if rng is not None:
            rng.shuffle(edges)
        arcs = self._orient(edges)
        # 3. One-way streets (and loops), then repair the balance with shortest paths.
        for s in streets:
            if s.direction != 2 or s.a == s.b:
                arcs.append((s.a, s.b, s.id, True))
        balance = {}
        for a, b, _, _ in arcs:
            balance[a] = balance.get(a, 0) + 1
            balance[b] = balance.get(b, 0) - 1
        need_out = {v: -x for v, x in balance.items() if x < 0}
        need_in = {v: x for v, x in balance.items() if x > 0}
        for u, v in _match(self.forward, need_out, need_in, neighbours):
            steps = _path(self.forward, u, v)
            arcs.extend((a, b, sid, False) for a, b, sid in steps)
        if need_out:
            raise PostmanError("the tour cannot be balanced")
        # 4. Join every component to the depot's component.
        self._connect(arcs)
        if rng is not None:
            rng.shuffle(arcs)
        # 5. Hierholzer from the depot.
        out = {}
        for index, arc in enumerate(arcs):
            out.setdefault(arc[0], []).append(index)
        pointer = {v: 0 for v in out}
        stack = [(self.depot, -1)]
        order = []
        while stack:
            v, arrived = stack[-1]
            options = out.get(v)
            if options is not None and pointer[v] < len(options):
                index = options[pointer[v]]
                pointer[v] += 1
                stack.append((arcs[index][1], index))
            else:
                stack.pop()
                if arrived >= 0:
                    order.append(arrived)
        if len(order) != len(arcs):
            raise PostmanError("the tour is not connected")
        order.reverse()
        return [arcs[i] for i in order]

    def _orient(self, edges) -> list:
        incident = {}
        for index, (a, b, _, _) in enumerate(edges):
            incident.setdefault(a, []).append(index)
            incident.setdefault(b, []).append(index)
        # Junctions left odd (no partner found) are tied to one dummy junction.
        dummy = -1
        leftovers = [v for v, items in incident.items() if len(items) % 2]
        all_edges = list(edges)
        for v in leftovers:
            incident.setdefault(dummy, []).append(len(all_edges))
            incident[v].append(len(all_edges))
            all_edges.append((v, dummy, -1, False))
        used = bytearray(len(all_edges))
        pointer = {v: 0 for v in incident}
        arcs = []
        for start in incident:
            current = start
            while True:
                items = incident[current]
                p = pointer[current]
                while p < len(items) and used[items[p]]:
                    p += 1
                pointer[current] = p
                if p == len(items):
                    break
                index = items[p]
                used[index] = 1
                a, b, sid, serves = all_edges[index]
                other = b if a == current else a
                if sid >= 0:
                    arcs.append((current, other, sid, serves))
                current = other
        return arcs

    def _connect(self, arcs) -> None:
        root = {}

        def find(x):
            while root[x] != x:
                root[x] = root[root[x]]
                x = root[x]
            return x

        for a, b, _, _ in arcs:
            root.setdefault(a, a)
            root.setdefault(b, b)
            ra, rb = find(a), find(b)
            if ra != rb:
                root[ra] = rb
        root.setdefault(self.depot, self.depot)
        members = {}
        for v in root:
            members.setdefault(find(v), []).append(v)
        remaining = len(members) - 1
        if remaining == 0:
            return
        joined = {find(self.depot)}
        dist, prev, heap = {}, {}, []

        def seed(nodes):
            for x in nodes:
                dist[x] = 0
                prev[x] = None
                heappush(heap, (0, x))

        seed(members[find(self.depot)])
        two_way_ids = {s.id for s in self.instance.streets if s.direction == 2}
        while heap and remaining:
            d, x = heappop(heap)
            if d != dist[x]:
                continue
            if x in root and find(x) not in joined:
                steps = []
                y = x
                while prev[y] is not None:
                    p, sid = prev[y]
                    steps.append((p, y, sid))
                    y = p
                steps.reverse()
                if all(sid in two_way_ids for _, _, sid in steps):
                    back = [(b, a, sid) for a, b, sid in reversed(steps)]
                else:
                    back = _path(self.forward, x, y)
                    if back is None:
                        raise PostmanError("a required street has no way back")
                arcs.extend((a, b, sid, False) for a, b, sid in steps)
                arcs.extend((a, b, sid, False) for a, b, sid in back)
                joined.add(find(x))
                remaining -= 1
                seed(members[find(x)])
                continue
            for y, t, sid in self.forward[x]:
                nd = d + t
                if nd < dist.get(y, INF):
                    dist[y] = nd
                    prev[y] = (x, sid)
                    heappush(heap, (nd, y))
        if remaining:
            raise PostmanError("a required street cannot be reached from the depot")

    # -- cutting the tour into routes -------------------------------------------

    def cut(self, walk) -> list:
        """Fewest routes: each takes as many consecutive services as fit in T."""
        limit = self.instance.max_time
        cumulative = [0]
        for _, _, sid, _ in walk:
            cumulative.append(cumulative[-1] + self.time[sid])
        services = [i for i, arc in enumerate(walk) if arc[3]]
        pieces = []
        i = 0
        while i < len(services):
            first = services[i]
            base = self.from_depot[walk[first][0]] - cumulative[first]
            last = -1
            j = i
            while j < len(services):
                position = services[j]
                if base + cumulative[position + 1] + self.to_depot[walk[position][1]] > limit:
                    break
                last = j
                j += 1
            if last < 0:
                raise PostmanError(f"street {walk[first][2]} does not fit in a route")
            pieces.append((first, services[last]))
            i = last + 1
        return pieces

    def route(self, vehicle_id: int, walk, piece) -> VehicleRoute:
        vehicle_type = self.instance.vehicle_types[vehicle_id]
        route = VehicleRoute(vehicle_id, vehicle_type, VEHICLE_CAPACITIES[vehicle_type],
                             self.depot, [self.depot])
        if piece is None:
            return route
        first, last = piece
        # depot -> first service
        steps = []
        x = walk[first][0]
        while x != self.depot:
            p, sid = self.prev_out[x]
            steps.append((x, sid))
            x = p
        for node, sid in reversed(steps):
            route.junctions.append(node)
            route.street_ids.append(sid)
        for a, b, sid, serves in walk[first:last + 1]:
            route.junctions.append(b)
            route.street_ids.append(sid)
            if serves:
                route.cleaned_street_ids.append(sid)
        # last service -> depot (prev_home points one step closer to the depot)
        x = walk[last][1]
        while x != self.depot:
            p, sid = self.prev_home[x]
            route.junctions.append(p)
            route.street_ids.append(sid)
            x = p
        route.total_time = sum(self.time[sid] for sid in route.street_ids)
        return route

    def plan(self, streets, tries: int = 20):
        """A tour and at most len(self.vehicles) pieces, or None.

        The tour is a cycle, so every service is a possible first stop; where
        the first route starts decides how well the rest pack into T.
        """
        if not streets:
            return [], []
        for attempt in range(tries + 1):
            walk = self.tour(streets, rng=random.Random(attempt) if attempt else None)
            starts = [i for i, arc in enumerate(walk) if arc[3]]
            step = max(1, len(starts) * len(walk) // 4_000_000)
            for start in [0] + starts[::step]:
                rotated = walk[start:] + walk[:start] if start else walk
                pieces = self.cut(rotated)
                if len(pieces) <= len(self.vehicles):
                    return rotated, pieces
            if len(walk) > 20_000:
                break
        return None

    def solve(self) -> Solution:
        routes = {route.vehicle_id: route for route in self.class_routes()}
        return Solution([routes.get(v) or self.route(v, [], None)
                         for v in range(self.instance.num_vehicles)])

    def class_routes(self) -> list:
        """Routes of self.vehicles over the streets this vehicle type is given."""
        mandatory = self.required(with_optional=False)
        optional = [s for s in self.required() if s.category == "O"]
        # Nearest optional streets are kept first when not everything fits.
        optional.sort(key=lambda s: (self.from_depot[s.a] + self.to_depot[s.b], s.id))
        found = None
        for tenths in range(10, -1, -1):
            keep = optional[:len(optional) * tenths // 10]
            found = self.plan(mandatory + keep)
            if found is not None or not optional:
                break
        if found is None:
            raise PostmanError("the mandatory streets do not fit in the fleet's time")
        walk, pieces = found
        plan = dict(zip(self.vehicles, pieces))
        routes = [self.route(v, walk, plan.get(v)) for v in self.vehicles]
        if tenths < 10:
            self._clean_passed(routes, optional)
        return routes

    def _clean_passed(self, routes, optional) -> None:
        """Dropped optional streets are still cleaned where a route drives over them."""
        cleaned = {sid for r in routes for sid in r.cleaned_street_ids}
        wanted = {s.id for s in optional} - cleaned
        for route in routes:
            if route.capacity != self.capacity:
                continue
            for sid in route.street_ids:
                if sid in wanted:
                    wanted.discard(sid)
                    route.cleaned_street_ids.append(sid)


def solve_mixed(instance: Instance) -> Solution:
    """Mixed fleet: one tour per vehicle type.

    Every street goes to the smallest vehicle type that can clean it, so no
    water is wasted when the fleet has a vehicle of each street's requirement.
    """
    base = Postman(instance)
    capacities = sorted({VEHICLE_CAPACITIES[t] for t in instance.vehicle_types})
    share = {capacity: set() for capacity in capacities}
    for street in instance.streets:
        if street.category in "MO":
            for capacity in capacities:
                if capacity >= street.requirement:
                    share[capacity].add(street.id)
                    break
    routes = {}
    for capacity in capacities:
        part = copy.copy(base)
        part.capacity = capacity
        part.vehicles = [i for i, t in enumerate(instance.vehicle_types)
                         if VEHICLE_CAPACITIES[t] == capacity]
        part.only = share[capacity]
        for route in part.class_routes():
            routes[route.vehicle_id] = route
    return Solution([routes[v] for v in range(instance.num_vehicles)])


def solve(instance: Instance, **_ignored) -> Solution:
    try:
        if len(set(instance.vehicle_types)) > 1:
            return solve_mixed(instance)
        return Postman(instance).solve()
    except PostmanError:
        # Too tight for one tour (or a mixed fleet too small): the recursive
        # construction still finds a valid solution in most of these cases.
        from . import recursive
        return recursive.solve(instance)
