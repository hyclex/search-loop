"""Record setup dispatches and import verified compiler rollout evidence into a v1 profile."""

import argparse
from bisect import bisect_right
from collections import Counter
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import sys
import tempfile
import tomllib
from uuid import UUID

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "runtime"))
from harness_profile import Recorder, events, timestamp, require

ROLES = ("Compile-Planner", "Compile-Implementer")
STATUSES = ("succeeded", "failed", "cancelled")
FIELDS = ("input_tokens", "cached_input_tokens", "output_tokens")
UNKNOWN = {"unavailable": "No attributable host receipt"}


def now():
    return datetime.now(timezone.utc).isoformat()


def evidence(value):
    return {"inline": value} if value is not None else {"unavailable": "Not observed"}


class Capture:
    def __init__(self, path, session, crew, digest):
        self.path = path
        self.recorder = Recorder(path)
        self.saved = {(e["operation_id"], e["phase"]): e for e in events(path)}
        self.identity = dict(session=session, crew=crew, plan=digest)
        self.setups = set()
        if ("setup", "start") in self.saved:
            root = self.saved["setup", "start"]["data"]
            require(
                all(root[k] == v for k, v in self.identity.items()), "Profile belongs to another plan or crew"
            )
            self.setups.add(root["input"]["inline"]["setup_thread"])
        with sqlite3.connect(path) as db:
            db.execute("CREATE TABLE IF NOT EXISTS resumed_setups(thread TEXT PRIMARY KEY)")
            self.setups.update(row[0] for row in db.execute("SELECT thread FROM resumed_setups"))
            # Older profiles had a UNIQUE constraint on thread in addition to the attempt primary key.
            legacy = any(row[3] == "u" for row in db.execute("PRAGMA index_list(compiler_threads)"))
            if legacy:
                db.execute("ALTER TABLE compiler_threads RENAME TO legacy_threads")
            db.execute(
                "CREATE TABLE IF NOT EXISTS compiler_threads(attempt TEXT PRIMARY KEY, thread TEXT NOT NULL, mode TEXT NOT NULL, rollout TEXT)"
            )
            if legacy:
                db.execute("INSERT INTO compiler_threads SELECT * FROM legacy_threads ORDER BY rowid")
                db.execute("DROP TABLE legacy_threads")

    def record(self, op, phase, at, data):
        old = self.saved.get((op, phase))
        at = at or (old["at"] if old else now())
        if old:
            require(old["at"] == at and old["data"] == data, f"Conflicting {phase} for {op}")
            return
        if ("setup", "finish") in self.saved:
            source = data.get("source") if phase == "start" else self.saved[op, "start"]["data"]["source"]
            require(
                source == "rollout" and timestamp(at) <= timestamp(self.saved["setup", "finish"]["at"]),
                "Compilation already finished",
            )
        getattr(self.recorder, phase)(op, at, **data)
        self.saved[op, phase] = dict(at=at, data=data)

    def start(self, op, actor, kind, parent, at, payload, retry=None, **extra):
        self.record(
            op,
            "start",
            at,
            dict(
                self.identity,
                actor=actor,
                kind=kind,
                parent=parent,
                retry_of=retry,
                stage="compile",
                owner="search",
                source="setup" if kind in ("main", "assignment") else "rollout",
                input=evidence(payload),
                **extra,
            ),
        )

    def end(self, op, at, status, output, metrics=None, **extra):
        self.record(
            op, "finish", at, dict(status=status, output=evidence(output), metrics=metrics or {}, **extra)
        )

    def begin(self, setup, at):
        require(isinstance(setup, str) and setup.strip(), "Supply the setup thread ID")
        root = self.saved.get(("setup", "start"))
        if root is None or setup == root["data"]["input"]["inline"]["setup_thread"]:
            self.start("setup", "Compilation setup", "main", None, at, {"setup_thread": setup})
        elif setup not in self.setups:
            require(("setup", "finish") not in self.saved, "Compilation already finished")
            with sqlite3.connect(self.path) as db:
                child = db.execute("SELECT 1 FROM compiler_threads WHERE thread=?", (setup,)).fetchone()
                require(not child, "Compiler thread cannot be a setup thread")
                db.execute("INSERT INTO resumed_setups VALUES(?)", (setup,))
        self.setups.add(setup)

    def dispatch(self, attempt, role, at=None, note=None, retry=None):
        require(role in ROLES, "Unknown compiler role")
        require(("setup", "start") in self.saved, "Begin compilation first")
        self.start(
            "assignment:" + attempt,
            role,
            "assignment",
            "setup",
            at,
            note,
            retry="assignment:" + retry if retry else None,
        )

    def bind_thread(self, attempt, thread, mode, rollout=None):
        assignment = "assignment:" + attempt
        start = self.saved[assignment, "start"]
        require(mode in ("named", "delegated", "standalone"), "Unknown dispatch mode")
        UUID(thread)
        require(thread not in self.setups, "Wrong compiler thread")
        location = str(Path(rollout).resolve()) if rollout else None
        with sqlite3.connect(self.path) as db:
            bindings = db.execute(
                "SELECT attempt,mode,rollout FROM compiler_threads WHERE thread=? ORDER BY rowid", (thread,)
            ).fetchall()
            assignments = ["assignment:" + row[0] for row in bindings]
            current = db.execute(
                "SELECT thread,mode,rollout FROM compiler_threads WHERE attempt=?", (attempt,)
            ).fetchone()
            if current:
                require(current[:2] == (thread, mode), "Conflicting compiler thread binding")
                if location and location != current[2]:
                    db.execute("UPDATE compiler_threads SET rollout=? WHERE attempt=?", (location, attempt))
                location = location or current[2]
            else:
                if bindings:
                    prior = assignments[-1]
                    returned = self.saved.get((prior, "finish"))
                    require(
                        start["data"]["retry_of"] == prior
                        and start["data"]["actor"] == self.saved[prior, "start"]["data"]["actor"]
                        and mode == bindings[-1][1]
                        and returned is not None
                        and timestamp(returned["at"]) <= timestamp(start["at"]),
                        "Reusing a compiler thread requires a linked retry after its prior return",
                    )
                    location = location or bindings[-1][2]
                db.execute("INSERT INTO compiler_threads VALUES(?,?,?,?)", (attempt, thread, mode, location))
                assignments.append(assignment)
        return assignments, location

    def sync(self, attempt, thread, rollout=None, mode="named"):
        assignments, rollout = self.bind_thread(attempt, thread, mode, rollout)
        assignment = "assignment:" + attempt
        role = self.saved[assignment, "start"]["data"]["actor"]
        if rollout is None:
            archive = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")) / "sessions"
            matches = list(archive.glob(f"*/*/*/rollout-*-{thread}.jsonl"))
            require(len(matches) <= 1, "Multiple rollout files match; supply the exact --rollout")
            if not matches:
                return "Thread registered; rollout unavailable"
            rollout = matches[0]
        rows = []
        with Path(rollout).open("rb") as stream:
            for line in stream:
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError:
                    if line.endswith(b"\n"):
                        raise
                    break  # The active host may still be writing the final record.
        if not rows:
            return "Thread registered; waiting for rollout header"
        require(rows and rows[0]["type"] == "session_meta", "Missing initial compiler identity")
        meta = rows[0]["payload"]
        require(meta["id"] == thread, "Wrong compiler thread")
        source = meta.get("source")
        spawn = source.get("subagent", {}).get("thread_spawn", {}) if isinstance(source, dict) else {}
        if mode == "standalone":
            require(not spawn and not meta.get("parent_thread_id"), "Expected standalone invocation")
            setup = self.saved["setup", "start"]["data"]["input"]["inline"]["setup_thread"]
        else:
            setup = spawn.get("parent_thread_id")
            require(setup in self.setups, "Compiler parent does not match setup")
        actual_role = spawn.get("agent_role", meta.get("agent_role"))
        require(actual_role not in ROLES or actual_role == role, "Contradictory compiler role")
        if mode == "named":
            require(spawn.get("agent_role", meta.get("agent_role")) == role, "Compiler role mismatch")
        identity = {"thread_id": thread, "setup_thread": setup, "host_role": actual_role, "mode": mode}
        identity_op = "thread:" + thread
        at = rows[0]["timestamp"]
        self.start(identity_op, role, "thread_identity", assignments[0], at, identity)
        self.end(identity_op, at, "succeeded", None)
        if assignment != assignments[0]:
            # The existing thread was bound to this retry at dispatch, after its original spawn.
            identity_op += ":" + attempt
            at = self.saved[assignment, "start"]["at"]
            self.start(identity_op, role, "thread_identity", assignment, at, identity)
            self.end(identity_op, at, "succeeded", None)
        return self.ingest(rows, assignments, assignment, role, thread)

    def ingest(self, rows, assignments, requested, role, thread):
        # Forked rollouts contain copied parent task starts, contexts, messages and tool calls.
        # Only a thread-addressed observation can establish ownership of a turn.
        owned = {
            v["turn_id"]
            for row in rows
            for v in [row["payload"]]
            if v.get("thread_id") == thread
            and v.get("turn_id")
            and (
                row["type"] == "token_usage_record"
                or (row["type"] == "event_msg" and v.get("type") == "item_completed")
            )
        }
        # A host thread settings event switches from copied history to the child.
        own_stream = False
        for row in rows:
            v = row["payload"]
            if row["type"] == "session_meta":
                own_stream = False
            elif row["type"] == "event_msg" and v.get("type") == "thread_settings_applied":
                own_stream = v.get("thread_id") == thread
            elif own_stream and row["type"] == "event_msg" and v.get("type") == "task_started":
                owned.add(v["turn_id"])
        contexts = {
            row["payload"].get("turn_id"): row["payload"] for row in rows if row["type"] == "turn_context"
        }
        ended = {
            r["payload"].get("turn_id")
            for r in rows
            if r["type"] == "event_msg"
            and r["payload"].get("type") in ("task_complete", "turn_aborted", "task_failed")
        }
        owned &= contexts.keys() | ended
        active = None
        calls = {}
        seen = {}
        totals = Counter()
        turn_totals = Counter()
        result = {"responses": 0, "turns": 0}
        dispatches = [timestamp(self.saved[op, "start"]["at"]) for op in assignments]
        for index, row in enumerate(rows):
            v, family, at = row["payload"], row["type"], row["timestamp"]
            kind = v.get("type")
            if family == "event_msg" and kind == "task_started":
                active = v["turn_id"] if v["turn_id"] in owned else None
                if active:
                    # Use the turn start to select its assignment; cumulative receipts span the whole thread.
                    which = bisect_right(dispatches, timestamp(at)) - 1
                    require(which >= 0, "Turn precedes dispatch")
                    assignment = assignments[which]
                    turn = "turn:" + thread + ":" + active
                    context = contexts.get(active, {})
                    settings = {"effort": context["effort"]} if context.get("effort") else None
                    self.start(
                        turn,
                        role,
                        "agent_turn",
                        assignment,
                        at,
                        None,
                        model=evidence(context.get("model")),
                        settings=evidence(settings),
                    )
                    if assignment == requested:
                        result["turns"] += 1
                    turn_totals.clear()
                continue
            if not active or v.get("thread_id", thread) != thread or v.get("turn_id", active) != active:
                continue
            closed = self.saved.get((assignment, "finish"))
            if closed:
                require(timestamp(at) <= timestamp(closed["at"]), "Turn evidence extends beyond assignment")
            if family == "token_usage_record":
                receipt = v["response_id"]
                require(isinstance(receipt, str) and receipt, "Missing response identity")
                require(v.get("thread_id") == thread and v.get("turn_id") == active, "Unbound usage receipt")
                usage = {k: v["usage"][k] for k in FIELDS if k in v["usage"]}
                if receipt in seen:
                    require(seen[receipt] == (turn, usage), "Conflicting response identity")
                    continue
                seen[receipt] = (turn, usage)
                totals.update(usage)
                turn_totals.update(usage)
                for counter, field in ((totals, "thread_token_usage"), (turn_totals, "turn_token_usage")):
                    reported = v.get(field) or {}
                    require(
                        all(counter[k] == reported[k] for k in usage if k in reported),
                        f"Inconsistent compiler usage at {receipt}",
                    )
                op = "response:" + receipt
                metrics = {
                    k: {"value": val, "unit": "tokens", "scope": "operation"} for k, val in usage.items()
                }
                credit = (v.get("metrics") or {}).get("credits", {})
                if credit.get("unit") == "credits" and credit.get("scope") == "operation":
                    metrics["credits"] = credit
                self.start(op, role, "response_receipt", turn, at, None)
                self.end(op, at, "succeeded", {"response_id": receipt}, metrics)
                if assignment == requested:
                    result["responses"] += 1
            elif family == "response_item" and kind in ("custom_tool_call", "function_call"):
                op = "tool:" + thread + ":" + v["call_id"]
                self.start(
                    op,
                    role,
                    "tool",
                    turn,
                    at,
                    v.get("arguments", v.get("input")),
                    replay={"function": v["name"]},
                )
                calls[v["call_id"]] = op
            elif family == "response_item" and kind in ("custom_tool_call_output", "function_call_output"):
                if v["call_id"] in calls:
                    self.end(calls[v["call_id"]], at, "succeeded", v.get("output"))
            elif family == "response_item" and (
                kind == "agent_message" or (kind == "message" and v.get("role") in ("user", "assistant"))
            ):
                op = f"message:{turn}:{v.get('id') or index}"
                content = {"author": v.get("author", v.get("role")), "content": v.get("content")}
                self.start(op, role, "message", turn, at, content)
                self.end(op, at, "succeeded", None)
            elif family == "event_msg" and kind == "token_count":
                limits = v.get("rate_limits") or {}
                if limits.get("limit_id") == "codex":
                    for window in (limits.get("primary"), limits.get("secondary")):
                        if window and window.get("window_minutes") == 10080:
                            op = f"quota:{turn}:{index}"
                            self.start(op, "Account", "account_observation", turn, at, None)
                            self.end(
                                op,
                                at,
                                "succeeded",
                                None,
                                {
                                    "weekly_quota_remaining": {
                                        "scope": "account",
                                        "unit": "percent",
                                        "value": 100 - window["used_percent"],
                                    }
                                },
                                replay={"weekly_reset": window.get("resets_at")},
                            )
                            break
            elif family == "event_msg" and kind in ("task_complete", "turn_aborted", "task_failed"):
                metrics = {k: UNKNOWN for k in (*FIELDS, "credits", "provider_charge")}
                self.end(
                    turn,
                    at,
                    {"task_complete": "succeeded", "turn_aborted": "cancelled", "task_failed": "failed"}[
                        kind
                    ],
                    v.get("last_agent_message", v.get("reason")),
                    metrics,
                )
                active = None
        return result

    def finish(self, op, at, status, note):
        if op == "setup":
            require(
                all(
                    (key, "finish") in self.saved
                    for key, phase in self.saved
                    if key.startswith("assignment:") and phase == "start"
                ),
                "Compiler assignment still open",
            )
        self.end(op, at, status, note)


@contextmanager
def transaction(path, session, crew, digest):
    """Publish a validated batch atomically; concurrent collectors serialize on the phase."""
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (path.parent / ".capture.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        with tempfile.TemporaryDirectory(dir=path.parent) as temp:
            staging = Path(temp) / "profile.sqlite3"
            staging.touch(mode=0o600)
            if path.exists():
                shutil.copyfile(path, staging)
            capture = Capture(staging, session, crew, digest)
            yield capture
            # Both ends of every recorded compiler invocation belong inside its assignment.
            for (op, phase), event in capture.saved.items():
                start = capture.saved[op, "start"]["data"]
                if phase == "start" and start["parent"]:
                    require(
                        timestamp(event["at"]) >= timestamp(capture.saved[start["parent"], "start"]["at"]),
                        "Child operation precedes parent",
                    )
                if start["parent"]:
                    end = capture.saved.get((start["parent"], "finish"))
                    if end:
                        require(
                            timestamp(event["at"]) <= timestamp(end["at"]),
                            "Operation exceeds parent interval",
                        )
            os.replace(staging, path)


def import_manifest(c, manifest, directory):
    require(all(manifest[k] == c.identity[k] for k in ("session", "crew")), "Manifest campaign mismatch")
    require(manifest["plan_sha256"] == c.identity["plan"], "Manifest plan digest mismatch")
    if ("setup", "start") in c.saved:
        root = c.saved["setup", "start"]["data"]["input"]["inline"]["setup_thread"]
        require(root == manifest["setup_thread"], "Manifest initial setup thread mismatch")
    c.begin(manifest["setup_thread"], manifest["started_at"])
    setups = manifest.get("setup_threads", [])
    require(isinstance(setups, list), "Expected a list of additional setup threads")
    for setup in setups:
        c.begin(setup, None)
    # A final rollout can already contain every repair turn. Bind all intervals before reading it.
    syncs = []
    for item in manifest["assignments"]:
        attempt = item["attempt"]
        c.dispatch(attempt, item["role"], item["dispatched_at"], item.get("input"), item.get("retry_of"))
        if item.get("thread"):
            path = directory / item["rollout"] if item.get("rollout") else None
            mode = item.get("mode", "named")
            c.bind_thread(attempt, item["thread"], mode, path)
            syncs.append((attempt, item["thread"], path, mode))
        if item.get("returned_at"):
            c.finish("assignment:" + attempt, item["returned_at"], item["status"], item.get("output"))
    for args in syncs:
        print(c.sync(*args))
    if manifest.get("finished_at"):
        c.finish("setup", manifest["finished_at"], manifest["status"], manifest.get("output"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--crew-dir", type=Path, required=True)
    parser.add_argument("--plan", type=Path, required=True, help="pinned approved plan")
    parser.add_argument(
        "--raw-root", type=Path, help="default from bound settings, relative to workspace root"
    )
    parser.add_argument("--session", help="defaults to crew's session directory name")
    sub = parser.add_subparsers(dest="action", required=True)
    begin = sub.add_parser("begin")
    begin.add_argument("--setup-thread", default=os.environ.get("CODEX_THREAD_ID"))
    dispatch = sub.add_parser("dispatch")
    dispatch.add_argument("attempt")
    dispatch.add_argument("role", choices=ROLES)
    dispatch.add_argument("--retry-of")
    dispatch.add_argument("--note")
    sync = sub.add_parser("sync")
    sync.add_argument("attempt")
    sync.add_argument("--thread", required=True)
    sync.add_argument("--rollout", type=Path)
    sync.add_argument("--mode", choices=("named", "delegated", "standalone"), default="named")
    for name in ("return", "finish"):
        cmd = sub.add_parser(name)
        if name == "return":
            cmd.add_argument("attempt")
        cmd.add_argument("--status", required=True, choices=STATUSES)
        cmd.add_argument("--note")
    imp = sub.add_parser("import")
    imp.add_argument("manifest", type=Path)
    args = parser.parse_args()
    crew = args.crew_dir.resolve()
    session = args.session or crew.parents[1].name
    try:
        require(
            Path(session).name == session
            and session not in ("", ".", "..")
            and re.fullmatch(r"v_[0-9]+", crew.name),
            "Invalid session or crew version",
        )
        raw = args.raw_root
        if raw is None:
            raw = Path(tomllib.loads((crew / "bindings/settings.toml").read_text())["roots"]["RAW_ROOT"])
        path = raw / session / "compile" / crew.name / "profile.sqlite3"
        with transaction(path, session, crew.name, hashlib.sha256(args.plan.read_bytes()).hexdigest()) as c:
            if args.action == "begin":
                require(args.setup_thread, "Supply the setup thread ID")
                c.begin(args.setup_thread, None)
            elif args.action == "dispatch":
                c.dispatch(args.attempt, args.role, note=args.note, retry=args.retry_of)
            elif args.action == "sync":
                print(c.sync(args.attempt, args.thread, args.rollout, args.mode))
            elif args.action == "import":
                import_manifest(c, json.loads(args.manifest.read_text()), args.manifest.parent)
            else:
                c.finish(
                    "setup" if args.action == "finish" else "assignment:" + args.attempt,
                    None,
                    args.status,
                    args.note,
                )
        print(path)
    except (ValueError, KeyError, OSError, sqlite3.Error, TypeError) as exc:
        parser.exit(1, f"Compiler profile: {exc}\n")


if __name__ == "__main__":
    main()
