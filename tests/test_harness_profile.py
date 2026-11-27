import sqlite3
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "artifacts" / "runtime"))
from harness_profile import Recorder, events, validate


AT = "2026-11-26T12:00:00Z"
ROOT = dict(session="s", crew="v01", plan="r1", actor="Main", stage="launch",
            kind="main", source="host", owner="search", parent=None, retry_of=None,
            input={"inline": "start"})
CHILD = dict(ROOT, actor="FutureCompiler", kind="assignment", stage="compile",
             parent="root", input={"ref": "search/assignments/packet.json"})
DONE = dict(status="succeeded", output={"inline": "done"}, metrics={})


class ProfileTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "profile.sqlite3"

    def test_frozen_v1_and_additive_field(self):
        with sqlite3.connect(self.path) as db:
            db.executescript((HERE / "fixtures/harness_profile_v1.sql").read_text())
        self.assertEqual(validate(self.path), {"operations": 2, "unfinished": 0})
        before = list(events(self.path))
        self.assertEqual(before[2]["data"]["output"], {"inline": "done"})
        with sqlite3.connect(self.path) as db:
            db.execute("""UPDATE events SET data=json_set(data,'$.future',1) WHERE seq=2""")
        after = list(events(self.path))
        self.assertEqual(after[1]["data"].pop("future"), 1)
        self.assertEqual(before, after)
        self.assertEqual(validate(self.path)["operations"], 2)

    def test_overlap_resume_and_retry(self):
        recorder = Recorder(self.path)
        recorder.start("root", AT, **ROOT)
        recorder.start("compiler", AT, **CHILD)
        job = dict(CHILD, parent="compiler", stage="build", kind="tool", actor="builder")

        def dispatch(op):
            Recorder(self.path).start(op, AT, **job)

        with ThreadPoolExecutor(3) as pool:
            list(pool.map(dispatch, ["job1", "job2", "job1"]))
        self.assertEqual(validate(self.path)["unfinished"], 4)
        recorder = Recorder(self.path)
        failed = dict(DONE, status="failed", metrics={
            "credits": {"value": 0.5, "unit": "credits", "scope": "operation"}})
        recorder.finish("job1", AT, **failed)
        recorder.finish("job1", AT, **failed)
        recorder.start("job3", AT, **dict(job, retry_of="job1"))
        recorder.finish("job3", AT, **dict(DONE, metrics={"credits": {"unavailable": "no receipt"}}))
        for key in ("job2", "compiler", "root"):
            recorder.finish(key, AT, **DONE)
        self.assertEqual(validate(self.path), {"operations": 5, "unfinished": 0})
        trace = list(events(self.path))
        jobs = [e for e in trace if e["data"].get("stage") == "build"]
        self.assertEqual({e["operation_id"] for e in jobs}, {"job1", "job2", "job3"})
        self.assertEqual(jobs[-1]["data"]["retry_of"], "job1")
        credits = [e["data"]["metrics"]["credits"] for e in trace if "credits" in e["data"].get("metrics", {})]
        self.assertEqual(sum(c["value"] for c in credits if "value" in c), 0.5)
        self.assertEqual(sum("unavailable" in c for c in credits), 1)

    def test_reject_invalid_events_and_conflicting_redelivery(self):
        recorder = Recorder(self.path)
        recorder.start("root", AT, **ROOT)
        for data in (ROOT, dict(CHILD, parent="missing"), dict(CHILD, retry_of="missing"),
                     dict(CHILD, session="other"), dict(CHILD, kind="model_call"),
                     dict(CHILD, input={"inline": 0, "unavailable": "unknown"})):
            with self.subTest(data=data), self.assertRaises(ValueError):
                recorder.start("child", AT, **data)
        recorder.start("turn", AT, **dict(CHILD, kind="agent_turn", model={"inline": "M"},
                                          settings={"unavailable": "host omitted"}))
        with self.assertRaisesRegex(ValueError, "usage"):
            recorder.finish("turn", AT, **DONE)
        with self.assertRaisesRegex(ValueError, "conflicting redelivery"):
            recorder.start("root", AT, **dict(ROOT, stage="changed"))
        self.assertEqual(validate(self.path)["operations"], 2)

    def test_physical_usage_and_quota_observation(self):
        recorder = Recorder(self.path)
        recorder.start("root", AT, **ROOT)
        request = [{"role": "user", "content": "inspect"}]
        recorder.start("call", AT, **dict(CHILD, source="provider", kind="model_call",
                                          owner="candidate", input={"inline": request},
                                          model={"inline": "M"}, settings={"inline": {}}))
        usage = {"input_tokens": {"value": 5, "unit": "tokens", "scope": "operation"},
                 "output_tokens": {"value": 0, "unit": "tokens", "scope": "operation"},
                 "provider_charge": {"value": 0.03, "unit": "CAD", "scope": "operation"},
                 "credits": {"unavailable": "no attributable credit receipt"},
                 "weekly_quota_remaining": {"value": 82, "unit": "percent", "scope": "account"}}
        for key, unit in (("provider_charge", "tokens"), ("input_tokens", "CAD")):
            invalid = {**usage, key: {**usage[key], "unit": unit}}
            with self.subTest(key=key), self.assertRaises(ValueError):
                recorder.finish("call", AT, **dict(DONE, metrics=invalid))
        recorder.finish("call", AT, **dict(DONE, metrics=usage))
        trace = list(events(self.path))
        self.assertEqual(trace[1]["data"]["input"]["inline"], request)
        self.assertEqual(trace[2]["data"]["metrics"], usage)
        self.assertEqual(validate(self.path)["unfinished"], 1)

    def test_read_only_validation(self):
        with self.assertRaises(sqlite3.Error):
            validate(self.path)
        self.assertFalse(self.path.exists())
        with sqlite3.connect(self.path) as db:
            db.execute("PRAGMA user_version = 2")
        for open_profile in (validate, Recorder):
            with self.assertRaisesRegex(ValueError, "unsupported profile version"):
                open_profile(self.path)
