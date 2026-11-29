"""Evaluate one solver on a matched graph split. Run from the workspace root."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from time import monotonic

from greedy import solve as greedy
from dataset import CACHE, MANIFEST, SPLITS, load_graph
from score import cut_weight


# The subprocess receives one case and returns labels. The parent owns scoring.
WORKER = """
import json, os, runpy, sys
os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
solve = runpy.run_path(sys.argv[1])["solve"]
print(json.dumps(solve(**json.load(sys.stdin))))
"""


def evaluate(solver, config, split, cache=CACHE):
    cases = []
    for index, (name, digest) in enumerate(MANIFEST[split].items()):
        n, edges = load_graph(name, split, cache, download=False)
        reference = cut_weight(n, edges, greedy(n, edges, index, {}))
        case = {"case": index, "graph": name, "sha256": digest, "seed": index,
                "baseline": reference}
        start = monotonic()
        try:
            result = subprocess.run(
                [sys.executable, "-I", "-B", "-c", WORKER, str(solver.resolve())],
                input=json.dumps(dict(n=n, edges=edges, seed=index, config=config)),
                capture_output=True, text=True, timeout=1, check=True,
            )
            labels = json.loads(result.stdout)
            case["weight"] = cut_weight(n, edges, labels)
            case["labels"] = labels
        except subprocess.TimeoutExpired:
            case["error"] = "timeout"
        except subprocess.CalledProcessError as exc:
            case["error"] = f"solver exited {exc.returncode}"
        except (ValueError, UnicodeError) as exc:
            case["error"] = str(exc)
        case["seconds"] = monotonic() - start
        cases.append(case)
    complete = all("weight" in case for case in cases)
    gain = None
    if complete:
        gain = 100 * sum(case["weight"] / case["baseline"] - 1 for case in cases) / len(cases)
    return {"split": split, "eligible": complete, "mean_gain_pct": gain, "cases": cases}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("solver", type=Path)
    parser.add_argument("--config", type=Path, help="JSON object with variant parameters")
    parser.add_argument("--split", required=True, choices=SPLITS)
    parser.add_argument("--cache", type=Path, default=CACHE)
    args = parser.parse_args()
    if not hasattr(os, "sched_setaffinity"):
        parser.error("the one-CPU evaluation requires Linux")
    config = json.loads(args.config.read_text()) if args.config else {}
    if not isinstance(config, dict):
        parser.error("solver configuration must be a JSON object")
    result = evaluate(args.solver, config, args.split, args.cache)
    print(json.dumps(result, indent=2))
    sys.exit(0 if result["eligible"] else 1)
