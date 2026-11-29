"""Offline acceptance tests for the HTTP viewer's data service."""

import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "profiling"))
from serve import Collection
from accounting import critical, quota_epochs, statistics
from demo import create
from profile_data import Profile, read_evidence
from harness_profile import Recorder


class ViewerTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.catalog = Collection(self.root)

    def example(self):
        create(self.root)
        return Profile(self.catalog.path("parallel-search"))

    def frozen(self):
        path = self.root / "fixture/search/profile.sqlite3"
        path.parent.mkdir(parents=True)
        with sqlite3.connect(path) as db:
            db.executescript((HERE / "fixtures/harness_profile_v1.sql").read_text())
        return path

    def test_index_and_old_fixture(self):
        (self.root / "legacy").mkdir()
        self.assertEqual(self.catalog.index()["rows"], [])
        path = self.frozen()
        wrong = self.root / "other/search/profile.sqlite3"
        wrong.parent.mkdir(parents=True)
        with sqlite3.connect(wrong) as db:
            db.execute("pragma user_version=2")
        catalog = self.catalog.index()
        self.assertEqual(catalog["skipped"], 1)
        self.assertEqual([r["key"] for r in catalog["rows"]], ["fixture"])
        token = self.catalog.api("/api/open", {"campaign": "fixture"})["snapshot"]
        params = {"snapshot": token}
        with sqlite3.connect(path) as db:
            db.execute("delete from events where operation_id='main' and phase='finish'")
        self.assertEqual(self.catalog.index()["rows"][0]["status"], "unfinished")
        stats = self.catalog.api("/api/stats", params)
        self.assertEqual(stats["rows"][0]["input"], 2)
        self.assertEqual(stats["rows"][0]["units"], {"turn": 1})
        self.assertIsNone(stats["rows"][0]["pp"])
        self.assertIsNone(stats["rows"][0]["critical"])
        self.assertEqual(len(self.catalog.api("/api/replay", params)["events"]), 4)

    def test_demo_time_windows_and_queue(self):
        p = self.example()
        rows = {r["actor"]: r for r in statistics(p)["rows"]}
        self.assertEqual(rows["Planner"]["time"] + rows["Executor"]["time"], 16)
        self.assertEqual((rows["Planner"]["critical"], rows["Executor"]["critical"]), (0, 10))
        self.assertAlmostEqual(sum(r["pp"] or 0 for r in rows.values()), 2)
        self.assertEqual([g[0]["actor"] for g in statistics(p)["details"]], ["Executor", "Planner"])
        narrow = {r["actor"]: r for r in statistics(p, 4, 5)["rows"]}
        self.assertEqual(narrow["Planner"]["time"], 1)
        self.assertEqual(narrow["Executor"]["critical"], 1.25)
        self.assertEqual(narrow["Planner"]["count"], 1)
        self.assertEqual(narrow["Executor"]["count"], 0)
        bins = [statistics(p, i, i + 1)["rows"] for i in range(8)]
        self.assertEqual(sum(r["count"] for group in bins for r in group), 2)
        self.assertAlmostEqual(sum(r["pp"] or 0 for group in bins for r in group), 2)
        self.assertEqual(
            [e["queue"]["queue"] for e in p.timeline if "queue" in e], [["flip", "pair"], ["pair"], []]
        )
        self.assertEqual([e["test"] for e in p.timeline if "test" in e], ["flip", "pair"])
        self.assertEqual([e["quiet"] for e in p.timeline if "quiet" in e], [["Main", "pair"]] * 2)
        p.ops["flip"]["e"] = p.end
        self.assertIn("Tied", critical(p)[1])
        p.ops["pair"]["start"]["replay"]["predecessors"] = ["absent"]
        self.assertEqual(critical(p)[0], [])

    def test_quota_epochs(self):
        moves = [(1, 20, 1), (2, 19, 1), (3, 20, 1), (4, 19, 1), (5, 100, 2), (6, 97, 2)]
        self.assertEqual([d for _, d in quota_epochs(moves)], [1, 3])
        self.assertIsNone(next(quota_epochs([(1, 20, None), (2, 21, None)]))[1])

    def test_reference_boundaries_and_paging(self):
        root = self.root / "session"
        root.mkdir()
        (root / "protected").mkdir()
        (root / "protected/sealed").write_text("private")
        (root / "link").symlink_to(self.root)
        (root / "text").write_text("abcdéfg")
        for ref in ("missing", "link/outside", "../outside", "protected/sealed", str(root / "text")):
            self.assertIn("unavailable", read_evidence(root, {"ref": ref}, 32768))
        first = read_evidence(root, {"ref": "text"}, 5)
        last = read_evidence(root, {"ref": "text"}, 5, first["next"])
        self.assertEqual(first["text"] + last["text"], "abcdéfg")
        self.assertEqual(read_evidence(root, {"unavailable": "withheld"}, 8), {"unavailable": "withheld"})

    def test_verified_native_usage_and_fallback(self):
        path = self.frozen()
        turn = "turn:t:1"
        with sqlite3.connect(path) as db:
            db.execute("update events set operation_id=? where operation_id='turn'", (turn,))
            db.execute(
                """update events set data=json_set(data,'$.metrics.cached_input_tokens',
                       json('{"value":0,"unit":"tokens","scope":"inclusive"}'))
                       where phase='finish' and operation_id=?""",
                (turn,),
            )
        native = path.with_name("native.sqlite3")
        with sqlite3.connect(native) as db:
            db.execute("create table source(seq integer primary key,thread,turn,at,message,applied,method)")
            for inp, out, sum_in, sum_out in [(1, 0, 1, 0), (1, 0, 1, 0), (1, 1, 2, 1)]:

                def usage(i, o):
                    return {"inputTokens": i, "cachedInputTokens": 0, "outputTokens": o}

                event = {
                    "params": {
                        "turnId": "1",
                        "threadId": "t",
                        "tokenUsage": {"last": usage(inp, out), "total": usage(sum_in, sum_out)},
                    }
                }
                db.execute(
                    "insert into source values(null,'t','1',?,?,1,'thread/tokenUsage/updated')",
                    ("2026-11-26T12:00:02Z", json.dumps(event)),
                )
        self.assertEqual(statistics(Profile(path))["rows"][0]["units"], {"response": 2})
        with sqlite3.connect(native) as db:
            db.execute("delete from source where seq=3")
        self.assertEqual(statistics(Profile(path))["rows"][0]["units"], {"turn": 1})

    def test_nested_physical_calls_and_retry(self):
        path = self.frozen()
        p = Profile(path)
        recorder = Recorder(path)
        start = dict(p.ops["turn"]["start"], parent="turn", kind="model_call")
        finish = dict(p.ops["turn"]["finish"])
        finish["metrics"] = {
            k: dict(v, scope="operation") if "value" in v else v for k, v in finish["metrics"].items()
        }
        finish["metrics"]["credits"] = dict(value=0.25, scope="operation", unit="credits")
        at = "2026-11-26T12:00:01Z"
        recorder.start("attempt1", at, **start)
        recorder.finish("attempt1", at, **dict(finish, status="failed"))
        recorder.start("attempt2", at, **dict(start, retry_of="attempt1"))
        recorder.finish("attempt2", at, **finish)
        row = statistics(Profile(path))["rows"][0]
        self.assertEqual(
            (row["units"], row["credits"], row["input"], row["time"]), ({"request": 2}, 0.5, 4, 1)
        )
        with self.assertRaisesRegex(ValueError, "invalid ordered queue"):
            recorder.start("bad", at, **start)
            recorder.finish("bad", at, **dict(finish, replay={"queue": {"revision": 1, "queue": ["x", "x"]}}))
