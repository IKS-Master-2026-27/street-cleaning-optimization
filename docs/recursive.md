# Recursive solvers

Two construction algorithms next to the greedy baseline, selected with
`--algorithm recursive` or `--algorithm recursive-enum`. Both reuse the
baseline's routes and graph and its rule that a candidate is only feasible while
a shortest return to the depot still fits in the time limit.

A move is a shortest approach path plus one street to clean, so every move
cleans something and the recursion ends after at most one level per eligible
street. Recursive commits the nearest feasible target and rolls back a branch
that pays nothing. Recursive with Enumeration evaluates the width nearest
targets, enumerates their continuations lookahead levels deep and commits the
best value per second; it also enumerates its own budget, so it cannot score
below the plain recursion.

Vehicles are driven in increasing capacity, and the depot return is appended
last; a repair pass force-assigns any mandatory street left. Afterwards each
route cleans the eligible streets it already drives over, an optional street
only when that raises the score.

## Optional streets as targets

Routes used to target mandatory streets only, so an optional street was cleaned
only when a route happened to drive over it. `OptionalSpace` (in
`clipp/recursive.py`, a subclass of `SearchSpace`) also targets the optional
streets that raise the score. Each solver builds the routes in two ways and
keeps the valid solution with the higher score:

1. **After the mandatory streets.** Mandatory streets first, as before. Then
   every route continues, from where it stands, towards the optional streets
   that still fit before its return to the depot.
2. **With the mandatory streets.** Both kinds are targets from the start, so a
   route cleans an optional street when it is the nearest one. This drives less,
   but can leave a mandatory street without time. When at most 20 mandatory
   streets are left over, the construction starts again with those streets
   assigned first (up to 8 times).

A move is undone only before the recursion goes deeper. Undoing it afterwards
would also cut off the moves committed after it, which did not matter while
every target was mandatory. The recursion has one level per cleaned street, so
the solvers run in a thread with a large stack; the default stack overflows on
the largest cities.

`SearchSpace` itself is unchanged, so the solvers that build on it behave as
before.

### Results on the 100 test instances

Instances: `street-cleaning-optimization-test-instances` (all-L fleet, alpha
0.4). Results: `data/output/test_instances_100/<algorithm>/results.csv`,
written by `scripts/benchmark_instances.py`. "Before" is from that
repository's `results_hardened_100.csv`, measured on another machine.

| | recursive before | recursive | recursive-enum before | recursive-enum |
|---|---:|---:|---:|---:|
| Valid solutions | 100 | 100 | 100 | 100 |
| At the highest possible score | 0 | 99 | 0 | 99 |
| Mean gap to the highest score | 0.0222 | 0.00001 | 0.0208 | 0.00001 |
| Total run time, 100 instances | 173 s | 227 s | 837 s | 976 s |

The one instance below the highest score is US-Boonville (0.4650 against
0.4657), where the routes do not have time for the last optional streets. On
these instances enumeration adds nothing over the plain recursion.

Score is alpha * coverage + (1-alpha) * efficiency and is linear in the cleaned
set, so candidates are ranked by value per second. Both algorithms are
deterministic. Recursive costs O(M) levels, the enumerating variant
O(M * width^lookahead) probes. For instance_E the scores are 0.5539006806 and
0.5735244898.
