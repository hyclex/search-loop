# Weighted Max-Cut on Internet topologies

Split the vertices of each network into two groups. The score is the number of original network links with endpoints in different groups. Each case is a published operator topology. The tutorial evaluates eight development networks and reserves four for confirmation.

## Prepare the data

Run these commands from `tutorial/` with Python 3.11 or newer.

```sh
python3 -B problem/dataset.py
```

The [manifest](graphs.toml) lists the ordered graph IDs, upstream revision and SHA-256 of each original GraphML file. The loader fetches just those files, about 0.5 MB in total. It verifies cached bytes on use. A missing or damaged entry is fetched into the default `problem/cache/` and replaced atomically after verification. A failed download can be retried with the same command. Use `--cache DIRECTORY` on both the loader and evaluator to select another location.

| Split | Graphs in evaluation order |
| --- | --- |
| Development | AttMpls, Bellcanada, Deltacom, Esnet, Intellifiber, Interoute, Surfnet, TataNld |
| Confirmation | Colt, Garr, Renater2010, UsCarrier |

The split is fixed and public for reproducibility. During a campaign the trusted runner supplies the current graph to the solver and releases development evidence to planners. Keep confirmation inputs and results outside development worker views, including access through the shared data cache.

## Graph conversion

The loader sorts GraphML node IDs numerically, maps them to consecutive integers starting at zero, and retains isolated vertices. Each undirected link contributes one unit. A pair appearing three times becomes one edge of weight three. Self-loops contribute zero and are dropped. Coordinates, capacity annotations and labels are unused. The model optimizes link count. [Loader](dataset.py)

## Solver and evaluator

Implement `solve(n, edges, seed, config)` in one Python file. Edges contain integer triples `(a, b, weight)`. Return a list of exactly `n` binary integers. Each graph gets a fresh single-CPU Python process, a one-second wall limit including startup, and a solver seed equal to the zero-based case position. The greedy baseline assigns vertices in numeric order to maximize cut weight against already assigned neighbors. [Baseline](greedy.py) · [Score](score.py)

After preparation, check the greedy solver on the development graphs from the same directory on Linux.

```sh
python3 -B problem/evaluate.py problem/greedy.py --split development
```

The evaluator reads verified cache entries offline. Per case it reports graph identity and digest, seed, elapsed seconds, baseline weight, and either the returned partition and its recomputed cut weight or an error. Pass `--config FILE` for a candidate's JSON configuration. The ranking metric is the arithmetic mean of `100 × (candidate weight / greedy weight − 1)` across the complete split. Greedy should produce eight valid development cases and 0% gain. Invalid and timed-out cases make the batch ineligible. The CLI exits nonzero for an ineligible batch. The compiled host enforces file and network isolation when running crew-produced code. Use the standalone command for trusted solvers.

## Source and license

Simon Knight, Hung X. Nguyen, Nickolas Falkner, Rhys Bowden and Matthew Roughan, *The Internet Topology Zoo* (2011). The maintainers distribute the GraphML under CC BY 4.0. This tutorial selects 12 networks and applies the conversion above. The manifest pins revision `51118849b99534f01010d885d66321433a7eef9e`. [Paper](https://doi.org/10.1109/JSAC.2011.111002) · [Dataset repository](https://github.com/mroughan/InternetTopologyZoo) · [Upstream license](https://github.com/mroughan/InternetTopologyZoo/blob/51118849b99534f01010d885d66321433a7eef9e/LICENSE)
