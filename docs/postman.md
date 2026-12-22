# Postman solver

A route-first, cut-second solver, selected with `--algorithm postman`. It builds
one closed walk from the depot that cleans every required street once, then
cuts the walk into routes that fit in the time limit. The code is in
`clipp/postman.py` and uses the standard library only.

```powershell
python main.py data/input/hardened_instances/Presheva/instance.txt --algorithm postman
python -m unittest tests.test_postman
```

## Why a postman tour

The score is additive over cleaned streets (see `docs/dynamic-programming.md`),
so the set of streets worth cleaning is known before any routing: every
mandatory street, plus every optional street whose cleaning raises the score.
With an all-L fleet and alpha 0.4 these are the optional streets with
requirement 30. What is left is a routing problem: clean that set with at most
C routes of at most T.

On the hardened instances about 75% of the street length is required, so the
problem is close to "drive every street once" (the Chinese/Rural Postman
Problem). Driving time that cleans nothing comes from two sources: dead ends
and odd junctions, where some street must be driven twice. A postman tour
keeps exactly this repeated driving small, which a nearest-neighbour order
does not.

## Algorithm

1. **Required streets.** Mandatory streets and score-raising optional streets
   that a depot round trip can reach within T.
2. **Even junctions.** Over the two-way required streets, a junction with an odd
   number of required streets is paired with another odd junction close to it,
   and the shortest path between them is added as driving without cleaning.
   Pairs are chosen greedily, shortest first, among each junction's four nearest
   odd junctions.
3. **Orientation.** Every junction is now even, so the streets split into closed
   walks. Walking them gives each two-way street a direction with as many
   arrivals as departures at every junction.
4. **One-way streets.** They are added in their only direction. Junctions left
   with more arrivals than departures are paired with junctions that have the
   opposite surplus, again by shortest path.
5. **Connection.** Parts that are not connected to the depot's part are joined
   to it by a shortest round trip, nearest part first.
6. **Euler tour.** Hierholzer's algorithm walks every arc once, from the depot.
7. **Cut.** A route takes as many consecutive cleanings of the tour as fit in T,
   including the drive from the depot and back. For a fixed starting point this
   gives the fewest routes. The tour is a cycle, so every cleaning is tried as
   the starting point; this alone decides the tightest instances.
8. **If it does not fit.** A few other tours are tried (shuffled tie-breaks,
   fixed seeds). If C routes are still not enough, the farthest tenth of the
   optional streets is dropped and the steps are repeated, down to the mandatory
   streets alone. If even those do not fit, `recursive` is tried.

The solver is deterministic. Steps 2 to 6 need only local shortest-path
searches, and two full searches give the distances from and to the depot, so
the largest city (Yokohama, 142,690 junctions) takes about 7 seconds.

## Results on the 100 test instances

Instances: `street-cleaning-optimization-test-instances` (all-L fleet, alpha
0.4). Results: `data/output/test_instances_100/postman/results.csv`, written by
`scripts/benchmark_instances.py`. `dp-memo` was run on the same machine for
comparison.

| | postman | dp-memo |
|---|---:|---:|
| Valid solutions | 100 | 100 |
| At the highest possible score | 100 | 100 |
| Total run time, 100 instances | 43 s | 190 s |
| Mean share of the fleet's time used | 42.3% | 45.5% |

Postman uses less driving time than `dp-memo` on 91 instances and more on 7.
All 100 solution files were read back from disk and accepted by the
independent validator in `clipp/dp/objective.py`.

## Limits

- Built for a fleet of one vehicle type. With a mixed fleet it only uses the
  vehicles of the largest type, so the score is low; use another solver there.
- On the synthetic instances A to E (mixed fleet, little time) one tour does not
  fit, and the `recursive` fallback fails on them as well.
- The pairing in steps 2 and 4 is greedy, not a minimum-weight matching.
