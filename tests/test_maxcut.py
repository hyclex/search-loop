"""Offline tests of the tutorial benchmark, data cache and campaign records."""

import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

PROBLEM = Path(__file__).resolve().parents[1] / "tutorial/problem"
sys.path.insert(0, str(PROBLEM))
import dataset
from evaluate import evaluate
from measurements import render
from score import cut_weight

# Numeric order: 2, 9, 10, 20 (isolated). Two parallel 2--10 links.
XML = b"""<graphml xmlns="http://graphml.graphdrawing.org/xmlns">
<graph edgedefault="undirected"><node id="10"/><node id="2"/><node id="20"/><node id="9"/>
<edge source="10" target="2"/><edge source="2" target="10"/>
<edge source="2" target="2"/><edge source="9" target="10"/></graph></graphml>"""
DIGEST = hashlib.sha256(XML).hexdigest()


class MaxCutTest(unittest.TestCase):
    def test_labels_and_conversion(self):
        n, edges = dataset.parse_graphml(XML)
        self.assertEqual((n, edges), (4, [(0, 2, 2), (1, 2, 1)]))
        self.assertEqual(cut_weight(n, edges, [1, 1, 0, 0]), 3)
        for invalid in ([0], [0, 0, 0, 2], [False, 0, 0, 0]):
            with self.assertRaises(ValueError):
                cut_weight(n, edges, invalid)

    def test_pinned_partitions(self):
        development = dataset.MANIFEST["development"]
        confirmation = dataset.MANIFEST["confirmation"]
        self.assertEqual(list(development), "AttMpls Bellcanada Deltacom Esnet Intellifiber Interoute Surfnet TataNld".split())
        self.assertEqual(list(confirmation), "Colt Garr Renater2010 UsCarrier".split())
        self.assertTrue(development.keys().isdisjoint(confirmation))
        for digest in [*development.values(), *confirmation.values()]:
            self.assertRegex(digest, r"^[0-9a-f]{64}$")

    def test_cache(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(dataset, "urlopen") as fetch:
            cache = Path(tmp) / "cache"
            url = f"{dataset.MANIFEST['repository']}/{dataset.MANIFEST['revision']}/graphml/Test.graphml"
            fetch.return_value = io.BytesIO(XML)
            read = dataset.graphml_bytes
            self.assertEqual(read("Test", DIGEST, cache, download=True), XML)
            fetch.assert_called_once_with(url, timeout=30)
            fetch.reset_mock()
            for online in (True, False):
                self.assertEqual(read("Test", DIGEST, cache, download=online), XML)
            fetch.assert_not_called()
            path = cache / "Test.graphml"
            path.write_bytes(b"damaged")
            with self.assertRaisesRegex(ValueError, "Missing or corrupt"):
                read("Test", DIGEST, cache, download=False)
            fetch.return_value = io.BytesIO(b"wrong download")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                read("Test", DIGEST, cache, download=True)
            self.assertEqual(path.read_bytes(), b"damaged")
            fetch.return_value = io.BytesIO(XML)
            self.assertEqual(read("Test", DIGEST, cache, download=True), XML)
            self.assertEqual(path.read_bytes(), XML)

    @unittest.skipUnless(hasattr(os, "sched_getaffinity"), "Linux CPU affinity")
    def test_cached_evaluation(self):
        fixture = {"Example": DIGEST, "Second": DIGEST, "Third": DIGEST}
        with tempfile.TemporaryDirectory() as tmp, patch.dict(dataset.MANIFEST, development=fixture):
            cache = Path(tmp)
            for name in fixture:
                (cache / f"{name}.graphml").write_bytes(XML)
            with patch.object(dataset, "urlopen", side_effect=AssertionError("unexpected network")):
                good = evaluate(PROBLEM / "greedy.py", {}, "development", cache)
                self.assertTrue(good["eligible"])
                self.assertEqual(good["mean_gain_pct"], 0)
                self.assertEqual([c["graph"] for c in good["cases"]], list(fixture))
                solver = cache / "solver.py"
                solver.write_text("def solve(n, edges, seed, config):\n"
                                  "    if seed == 0: return []\n"
                                  "    if seed == 1:\n"
                                  "        import time\n"
                                  "        time.sleep(3)\n"
                                  "    return [config['side']] * n\n")
                result = evaluate(solver, {"side": 1}, "development", cache)
            self.assertFalse(result["eligible"])
            self.assertIsNone(result["mean_gain_pct"])
            self.assertIn("binary", result["cases"][0]["error"])
            self.assertEqual(result["cases"][1]["error"], "timeout")
            self.assertEqual(result["cases"][2]["weight"], 0)

    def test_attempts_freeze_release_and_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            session = Path(tmp) / "tutorial/auto_explore/trial"
            raw = Path(tmp) / "tutorial/raw_logs/auto_explore/trial"
            session.mkdir(parents=True)
            (raw / "search").mkdir(parents=True)
            roster = {"dev": {}, "retry": {}, "conf": {}}
            (session / "state.json").write_text(json.dumps({"jobs": roster}))
            for attempt in roster:
                split = "confirmation" if attempt == "conf" else "development"
                dest = raw / "runs" / attempt
                (dest / "inputs").mkdir(parents=True)
                record = {"run_id": attempt, "status": "failed" if attempt == "dev" else "completed", "split": split}
                (dest / "run_manifest.json").write_text(json.dumps(record))
                if attempt == "dev":
                    continue
                (dest / "inputs/graphs.toml").write_text(f'[{split}]\nExample="{DIGEST}"\n')
                result = {"split": split, "eligible": True, "cases": [
                    {"graph": "Example", "sha256": DIGEST, "seed": 0, "weight": 7, "baseline": 6}]}
                (dest / "result.json").write_text(json.dumps(result))
            table = render(session, raw)
            self.assertEqual(table.count("+16.667%"), 1)
            self.assertIn("failed", table)
            self.assertIn("sealed", table)
            freeze = json.dumps({"run_ids": ["conf"]}).encode()
            (session / "confirmation_freeze.json").write_bytes(freeze)
            release = raw / "search/report-release.json"
            release.write_text(json.dumps({"freeze_sha256": "wrong", "run_ids": ["conf"]}))
            with self.assertRaisesRegex(ValueError, "freeze"):
                render(session, raw)
            release.write_text(json.dumps({"freeze_sha256": hashlib.sha256(freeze).hexdigest(), "run_ids": ["conf"]}))
            table = render(session, raw)
            self.assertEqual(table.count("+16.667%"), 2)
            self.assertIn("raw_logs/auto_explore/trial/runs/conf/run_manifest.json", table)
            (session / "state.json").write_text(json.dumps({"jobs": {}}))
            with self.assertRaisesRegex(ValueError, "directories differ"):
                render(session, raw)
