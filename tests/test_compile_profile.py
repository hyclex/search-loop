"""Offline dispatch, attribution and publication checks for compiler profiling."""

import hashlib
import json
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
import unittest
from uuid import uuid4

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "artifacts/compile"), str(HERE.parent / "profiling")]
from compile_profile import import_manifest, transaction
from profile_data import Profile
from accounting import statistics
from serve import Collection
from demo import create


class CompilationTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.raw = Path(temp.name)
        self.session = "parallel-search"
        self.path = self.raw / self.session / "compile/v_01/profile.sqlite3"
        self.thread = str(uuid4())
        self.setup = str(uuid4())
        self.digest = hashlib.sha256(b"approved plan").hexdigest()
        self.transcript = self.raw / "child.jsonl"
        self.trace = []
        self.event(
            1,
            "session_meta",
            id=self.thread,
            source={
                "subagent": {
                    "thread_spawn": {"parent_thread_id": self.setup, "agent_role": "Compile-Planner"}
                }
            },
        )
        self.event(1, "session_meta", id=self.setup)
        self.event(1, "event_msg", type="task_started", turn_id="copied")
        self.event(1, "response_item", type="function_call", call_id="foreign", arguments="private")
        self.event(1, "response_item", type="message", role="assistant", content="parent history")
        self.event(2, "event_msg", type="thread_settings_applied", thread_id=self.thread)
        self.event(2, "event_msg", type="task_started", turn_id="mine")
        self.event(2, "turn_context", turn_id="mine", model="fixture", effort="high")
        for sender in ("user", "assistant", "developer", "system"):
            self.event(2, "response_item", type="message", role=sender, content=[{"text": f"from {sender}"}])
        self.event(
            2, "response_item", type="function_call", name="read", arguments="compiler input", call_id="1"
        )
        self.event(3, "response_item", type="function_call_output", call_id="1", output="compiler result")
        usage = dict(input_tokens=12, output_tokens=4, cached_input_tokens=2)
        self.event(
            3,
            "token_usage_record",
            thread_id=self.thread,
            turn_id="mine",
            response_id="abc",
            usage=usage,
            turn_token_usage=usage,
            thread_token_usage=usage,
        )
        self.trace.append(self.trace[-1])
        self.event(
            3, "token_usage_record", thread_id="other", turn_id="mine", response_id="wrong", usage=usage
        )
        self.event(4, "event_msg", type="task_complete", turn_id="mine", last_agent_message="done")
        self.save()

    def at(self, n):
        return f"2026-11-27T10:00:{n:02}Z"

    def event(self, n, family, **payload):
        self.trace.append(dict(timestamp=self.at(n), type=family, payload=payload))

    def save(self):
        self.transcript.write_text("".join(json.dumps(e) + "\n" for e in self.trace))

    def edit(self):
        return transaction(self.path, self.session, "v_01", self.digest)

    def manifest(self):
        return dict(
            session=self.session,
            crew="v_01",
            plan_sha256=self.digest,
            setup_thread=self.setup,
            started_at=self.at(0),
            finished_at=self.at(6),
            status="succeeded",
            assignments=[
                dict(
                    attempt="a",
                    role="Compile-Planner",
                    dispatched_at=self.at(0),
                    returned_at=self.at(1),
                    status="failed",
                ),
                dict(
                    attempt="b",
                    role="Compile-Planner",
                    retry_of="a",
                    dispatched_at=self.at(1),
                    thread=self.thread,
                    rollout=self.transcript.name,
                    returned_at=self.at(5),
                    status="succeeded",
                ),
            ],
        )

    def test_import_ownership_and_atomic_conflict(self):
        for _ in range(2):
            with self.edit() as c:
                import_manifest(c, self.manifest(), self.raw)
        p = Profile(self.path)
        row = next(r for r in statistics(p)["rows"] if r["actor"] == "Compile-Planner")
        self.assertEqual(
            (row["units"], row["input"], row["output"], row["nlat"]), ({"response": 1}, 12, 4, 0)
        )
        self.assertEqual(len([r for r in p.ops.values() if r["kind"] == "agent_turn"]), 1)
        self.assertEqual(p.value("tool:" + self.thread + ":1", "output"), "compiler result")
        messages = [p.value(op, "input") for op, row in p.ops.items() if row["kind"] == "message"]
        self.assertCountEqual(
            messages,
            [{"author": sender, "content": [{"text": f"from {sender}"}]} for sender in ("user", "assistant")],
        )
        self.assertFalse(any("foreign" in k or "copied" in k for k in p.ops))
        self.assertEqual(p.ops["assignment:b"]["start"]["retry_of"], "assignment:a")
        before = self.path.read_bytes()
        for field in ("parent", "counter", "role"):
            original = json.loads(json.dumps(self.trace))
            if field == "parent":
                self.trace[0]["payload"]["source"]["subagent"]["thread_spawn"]["parent_thread_id"] = "wrong"
            elif field == "role":
                self.trace[0]["payload"]["source"]["subagent"]["thread_spawn"][
                    "agent_role"
                ] = "Compile-Implementer"
            else:
                next(r["payload"] for r in self.trace if r["type"] == "token_usage_record")[
                    "thread_token_usage"
                ] = dict(input_tokens=90)
            self.save()
            with self.assertRaises(ValueError), self.edit() as c:
                import_manifest(c, self.manifest(), self.raw)
            self.assertEqual(self.path.read_bytes(), before)
            self.trace = original

    def test_repair_on_returned_thread(self):
        manifest = self.manifest()
        first = manifest["assignments"][1]
        first.pop("retry_of")
        first.update(status="failed", output="launcher check failed")
        repair = dict(
            first, attempt="repair", retry_of=first["attempt"], dispatched_at=self.at(6),
            returned_at=self.at(9), status="succeeded", output="launcher check passed",
        )
        manifest.update(assignments=[first, repair], finished_at=self.at(10))
        with self.edit() as c:
            c.begin(self.setup, self.at(0))
            c.dispatch("b", "Compile-Planner", self.at(1))
            c.sync("b", self.thread, self.transcript)
            c.finish("assignment:b", self.at(5), "failed", first["output"])

        # Resume a profile saved by the original collector, with one binding per thread.
        with sqlite3.connect(self.path) as db:
            db.execute("DROP TABLE compiler_threads")
            db.execute("CREATE TABLE compiler_threads(attempt TEXT PRIMARY KEY, thread TEXT UNIQUE, "
                       "mode TEXT NOT NULL, rollout TEXT)")
            db.execute("INSERT INTO compiler_threads VALUES(?,?,?,?)",
                       ("b", self.thread, "named", str(self.transcript)))

        self.event(7, "event_msg", type="task_started", turn_id="repair")
        self.event(7, "turn_context", turn_id="repair", model="fixture", effort="high")
        usage = dict(input_tokens=7, output_tokens=2, cached_input_tokens=1)
        self.event(
            8, "token_usage_record", thread_id=self.thread, turn_id="repair", response_id="def",
            usage=usage, turn_token_usage=usage,
            thread_token_usage=dict(input_tokens=19, output_tokens=6, cached_input_tokens=3),
        )
        self.event(8, "event_msg", type="task_complete", turn_id="repair", last_agent_message="repaired")
        self.save()
        with self.assertRaises(ValueError), self.edit() as c:
            c.dispatch("unrelated", "Compile-Planner", self.at(6))
            c.sync("unrelated", self.thread, self.transcript)
        with self.edit() as c:
            c.dispatch("repair", "Compile-Planner", self.at(6), retry="b")
            c.sync("repair", self.thread)
            c.finish("assignment:repair", self.at(9), "succeeded", repair["output"])
            c.finish("setup", self.at(10), "succeeded", None)

        # Compare live capture, redelivery, and an import from the final, multi-turn rollout.
        live = Profile(self.path)
        for path in (self.path, self.raw / "imported.sqlite3"):
            with transaction(path, self.session, "v_01", self.digest) as c:
                import_manifest(c, manifest, self.raw)
            profile = Profile(path)
            self.assertEqual(profile.ops, live.ops)
            self.assertEqual(profile.ops["assignment:b"]["finish"]["status"], "failed")
            self.assertEqual(profile.ops["assignment:repair"]["start"]["retry_of"], "assignment:b")
            for turn, attempt in (("mine", "b"), ("repair", "repair")):
                self.assertEqual(profile.ops[f"turn:{self.thread}:{turn}"]["parent"], f"assignment:{attempt}")
            row = next(r for r in statistics(profile)["rows"] if r["actor"] == "Compile-Planner")
            self.assertEqual((row["units"], row["input"], row["output"]), ({"response": 2}, 19, 6))

    def test_resume_with_new_setup_thread(self):
        resumed = str(uuid4())
        manifest = dict(self.manifest(), setup_threads=[resumed])
        self.trace[0]["payload"]["source"]["subagent"]["thread_spawn"]["parent_thread_id"] = resumed
        self.save()
        with self.edit() as c:
            c.begin(self.setup, self.at(0))
        with self.assertRaises(ValueError), self.edit() as c:
            c.dispatch("b", "Compile-Planner", self.at(1))
            c.sync("b", self.thread, self.transcript)
        with self.edit() as c:
            c.begin(resumed, None)
            c.begin(resumed, None)
        for path in (self.path, self.raw / "imported.sqlite3"):
            with transaction(path, self.session, "v_01", self.digest) as c:
                import_manifest(c, manifest, self.raw)
            profile = Profile(path)
            self.assertEqual(profile.value("setup", "input")["setup_thread"], self.setup)
            self.assertEqual(profile.value("thread:" + self.thread, "input")["setup_thread"], resumed)
            self.assertEqual(profile.ops["response:abc"]["parent"], f"turn:{self.thread}:mine")
        with self.assertRaises(ValueError), self.edit() as c:
            c.begin(str(uuid4()), None)

    def test_resume_and_phase_discovery(self):
        with self.edit() as c:
            c.begin(self.setup, self.at(0))
            c.dispatch("a", "Compile-Planner", self.at(1))
        with self.edit() as c:
            c.finish("assignment:a", self.at(5), "succeeded", "done")
            c.finish("setup", self.at(6), "succeeded", "ready")
        # The host may only expose the rollout after setup has returned.
        with self.edit() as c:
            c.sync("a", self.thread, self.transcript)
        with transaction(
            self.path.parents[1] / "v_02/profile.sqlite3", self.session, "v_02", self.digest
        ) as c:
            c.begin(self.setup, self.at(10))
        collection = Collection(self.raw)
        self.assertEqual(collection.api("/api/open", {"campaign": self.session})["phase"], "v_02")
        create(self.raw)
        self.assertEqual(collection.index()["rows"][0]["phases"], ["search", "v_02", "v_01"])
        self.assertEqual(collection.api("/api/open", {"campaign": self.session})["phase"], "search")
        self.transcript.unlink()
        item = collection.api("/api/open", {"campaign": self.session, "phase": "v_01"})
        params = dict(snapshot=item["snapshot"])
        self.assertEqual(
            collection.api("/api/evidence", dict(params, op="tool:" + self.thread + ":1", field="input"))[
                "text"
            ],
            '"compiler input"',
        )
        self.assertTrue(collection.api("/api/replay", params)["events"])

    def test_failed_dispatch_does_not_block_retry_quota_estimate(self):
        complete = self.trace.pop()
        for at, used in ((3, 10), (4, 12)):
            window = dict(window_minutes=10080, used_percent=used, resets_at=123)
            self.event(at, "event_msg", type="token_count", rate_limits=dict(limit_id="codex", primary=window))
        self.trace.append(complete)
        self.save()
        with self.edit() as c:
            import_manifest(c, self.manifest(), self.raw)
        profile = Profile(self.path)
        self.assertEqual(profile.compiler_gaps, [])
        planner = next(r for r in statistics(profile)["rows"] if r["actor"] == "Compile-Planner")
        self.assertEqual(planner["pp"], 2)

    def test_failed_bound_thread_without_turn_evidence_is_a_coverage_gap(self):
        manifest = self.manifest()
        unavailable = self.raw / "empty.jsonl"
        unavailable.touch()
        manifest["assignments"][0].update(thread=str(uuid4()), rollout=unavailable.name)
        with self.edit() as c:
            import_manifest(c, manifest, self.raw)
        self.assertEqual(
            Profile(self.path).compiler_gaps, ["Compile-Planner · assignment:a: response coverage incomplete."]
        )
