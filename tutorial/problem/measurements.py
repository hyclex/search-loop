"""Render measurements.md from a consistent snapshot of the tutorial's attempt records."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import tomllib


def render(session, raw):
    jobs = json.loads((session / "state.json").read_bytes())["jobs"]
    runs = raw / "runs"
    attempts = {p.name for p in runs.iterdir() if p.is_dir()} if runs.exists() else set()
    if attempts != set(jobs):
        raise ValueError("state.json jobs and raw attempt directories differ")

    released = set()
    release = raw / "search/report-release.json"
    if release.exists():
        freeze = (session / "confirmation_freeze.json").read_bytes()
        receipt = json.loads(release.read_bytes())
        released = set(receipt["run_ids"])
        if receipt["freeze_sha256"] != hashlib.sha256(freeze).hexdigest() or not (
            released <= attempts and released <= set(json.loads(freeze)["run_ids"])
        ):
            raise ValueError("confirmation release does not match the freeze and admitted runs")

    rows = ["# Max-Cut measurements", "",
            "| Attempt | Split | Status | Valid cases | Mean gain over greedy |",
            "| --- | --- | --- | ---: | ---: |"]
    for attempt in jobs:
        folder = runs / attempt
        path = folder / "run_manifest.json"
        record = json.loads(path.read_bytes())
        if record["run_id"] != attempt:
            raise ValueError(f"Attempt identity mismatch in {path}")
        split, status = record["split"], record["status"]
        if split not in ("development", "confirmation"):
            raise ValueError(f"Unknown split in {path}")
        link = f"[{attempt}](<{os.path.relpath(path, session)}>)"
        if split == "confirmation" and attempt not in released:
            rows.append(f"| {attempt} | confirmation | sealed | — | — |")
            continue
        # Only expose a link once its contents are permitted in the report.
        score = "—"
        coverage = "—"
        if (folder / "result.json").exists() or status == "completed":
            result = json.loads((folder / "result.json").read_bytes())
            with (folder / "inputs/graphs.toml").open("rb") as stream:
                expected = tomllib.load(stream)[split]
            cases = result["cases"]
            observed = [(c["graph"], c["sha256"], c["seed"]) for c in cases]
            order = [(name, digest, i) for i, (name, digest) in enumerate(expected.items())]
            if result["split"] != split or observed != order[:len(cases)]:
                raise ValueError(f"Graph identities or order differ in {attempt}")
            valid = [c for c in cases if "weight" in c]
            coverage = f"{len(valid)}/{len(order)}"
            if status == "completed":
                if len(valid) != len(order) or not result["eligible"]:
                    raise ValueError(f"Incomplete scores in {attempt}")
                gain = sum((c["weight"] / c["baseline"] - 1) for c in valid) * 100 / len(valid)
                score = f"{gain:+.3f}%"
        rows.append(f"| {link} | {split} | {status} | {coverage} | {score} |")
    return "\n".join(rows) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("session", type=Path, help="EXP_ROOT/<session_id>")
    parser.add_argument("raw", type=Path, help="RAW_ROOT/<session_id>")
    args = parser.parse_args()
    print(render(args.session, args.raw), end="")
