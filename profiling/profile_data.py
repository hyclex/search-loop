"""Read one committed Search Loop trace and its registered evidence."""

from collections import defaultdict
from contextlib import closing
import codecs
import json
from pathlib import Path
import sqlite3
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "artifacts/runtime"))
from harness_profile import check_event, snapshot_events, timestamp


def obj(value):
    return value if isinstance(value, dict) else {}


def decoded(value):
    try:
        return json.loads(value) if isinstance(value, str) else value
    except ValueError:
        return None


def read_evidence(directory, source, limit, offset=0):
    if "unavailable" in source:
        return {"unavailable": source["unavailable"]}
    if "inline" in source:
        raw = json.dumps(source["inline"], ensure_ascii=False, indent=2).encode()
        chunk = raw[offset : offset + limit]
        size = len(raw)
    else:
        ref = source.get("ref")
        if not isinstance(ref, str):
            return {"unavailable": "No recorded value"}
        rel = Path(ref)
        if rel.is_absolute() or ".." in rel.parts:
            return {"unavailable": "Reference outside session"}
        try:
            target = (directory / rel).resolve(strict=True)
            parts = target.relative_to(directory).parts
            if any(p in {"protected", "sealed", "codex", ".codex"} for p in (*parts, *rel.parts)):
                return {"unavailable": "Restricted evidence"}
            if not target.is_file():
                return {"unavailable": "Reference is not a regular file"}
            with target.open("rb") as stream:
                stream.seek(offset)
                chunk = stream.read(limit)
                size = stream.seek(0, 2)
        except (ValueError, OSError, RuntimeError):
            return {"unavailable": "Missing or out-of-session evidence"}
    # A page boundary may bisect a multibyte character in a text payload.
    if offset + len(chunk) < size:
        decoder = codecs.getincrementaldecoder("utf-8")("replace")
        text = decoder.decode(chunk)
        tail, _ = decoder.getstate()
        return {"text": text, "next": offset + len(chunk) - len(tail)}
    return {"text": chunk.decode("utf-8", "replace"), "next": None}


def quota_reset(directory, data):
    reset = obj(data.get("replay")).get("weekly_reset")
    if reset is not None:
        return reset
    payload = obj(decoded(read_evidence(directory, data.get("output", {}), 32768).get("text")))
    for key in ("primary", "secondary"):
        window = obj(payload.get(key))
        if window.get("windowDurationMins") == 10080:
            return window.get("resetsAt")
    return None


class Profile:
    def __init__(self, path):
        self.path = path
        self.directory = (path.parent.parent if path.parent.name == "search" else path.parent).resolve()
        self.ops = {}
        self.timeline = []
        self.root = None
        self.receipts = []
        self.quota = []
        self.warnings = []
        self.compiler_gaps = []
        with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
            db.execute("BEGIN")
            self.load_events(db)
            root = self.ops[self.root]["start"]
            if root["stage"] == "compile" and root["actor"] == "Compilation setup":
                self.compiler_coverage(db)
        from accounting import prepare

        prepare(self)

    def load_events(self, db):
        starts = {}
        for event in snapshot_events(db):
            op, phase, at, data = (event[k] for k in ("operation_id", "phase", "at", "data"))
            check_event(op, phase, at, data, starts.get, self.root)
            instant = timestamp(at).timestamp()
            if phase == "start":
                if op in starts:
                    raise ValueError("duplicate start")
                starts[op] = (at, data)
                if self.root is None:
                    self.root = op
                self.ops[op] = {"start": data, "s": instant, "finish": {}, "e": None}
            else:
                self.ops[op].update(finish=data, e=instant)
            self.timeline.append(dict(id=op, phase=phase, at=at, t=instant, seq=event["seq"]))
        if self.root is None:
            raise ValueError("empty profile")
        self.timeline.sort(key=lambda e: (e["t"], e["seq"]))
        root = self.ops[self.root]
        self.start = root["s"]
        self.end = root["e"] if root["e"] is not None else self.timeline[-1]["t"]
        self.name = root["start"]["session"]
        self.status = root["finish"].get("status", "unfinished")
        self.describe()

    def compiler_coverage(self, db):
        # A binding exists even if the child rollout was unavailable during sync.
        bound = None
        registry = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='compiler_threads'")
        if registry.fetchone():
            bound = {
                f"assignment:{attempt}" for (attempt,) in db.execute("SELECT attempt FROM compiler_threads")
            }
        covered = {r["parent"] for r in self.ops.values() if r["kind"] == "response_receipt"}
        for op, row in self.ops.items():
            if row["kind"] != "assignment":
                continue
            turns = {k for k, r in self.ops.items() if r["parent"] == op and r["kind"] == "agent_turn"}
            if (
                not turns
                and bound is not None
                and op not in bound
                and row["finish"].get("status") in ("failed", "cancelled")
            ):
                continue
            if not turns or not turns <= covered:
                self.compiler_gaps.append(f"{row['actor']} · {op}: response coverage incomplete.")
        self.warnings.extend(self.compiler_gaps)
        self.warnings.append(
            "Quota readings are account-wide. Role estimates allocate the observed change across compiler usage and can include concurrent setup or other account activity."
        )

    def evidence(self, op, field, limit=256 * 1024, offset=0):
        source = self.ops[op]["finish" if field == "output" else "start"].get(field, {})
        return read_evidence(self.directory, source, limit, offset)

    def value(self, op, field):
        evidence = self.evidence(op, field)
        return decoded(evidence.get("text")) if evidence.get("next") is None else None

    def describe(self):
        for op, row in self.ops.items():
            d = row["start"]
            meta = obj(d.get("replay"))
            row.update(
                actor=d["actor"],
                kind=d["kind"],
                parent=d["parent"],
                owner=d["owner"],
                stage=d["stage"],
                tag=meta.get("function"),
                wait=meta.get("wait_target"),
            )
            if row["kind"] == "response_receipt" and row["parent"] in self.ops:
                turn = self.ops[row["parent"]]
                row.update(model=turn.get("model"), effort=turn.get("effort"))
            if row["kind"] == "tool" and row["tag"]:
                row["tool"] = row["tag"]
            if row["kind"] in {"agent_turn", "model_call"}:
                row["model"] = self.value(op, "model")
                settings = obj(self.value(op, "settings"))
                row["effort"] = settings.get("effort", settings.get("reasoning_effort"))
        for event in self.timeline:
            row = self.ops[event["id"]]
            if event["phase"] != "finish":
                continue
            data = row["finish"]
            meta = obj(data.get("replay"))
            if data["status"] == "succeeded" and isinstance(meta.get("queue"), dict):
                event["queue"] = meta["queue"]
            if meta.get("test"):
                event["test"] = str(meta["test"])
            if row["wait"] and meta.get("unchanged") is True and data["status"] == "succeeded":
                event["quiet"] = [row["actor"], row["wait"]]
            if row["kind"] in {"job", "item/tool/call"}:
                self.legacy_payload(event, row)
            measurement = obj(data["metrics"].get("weekly_quota_remaining"))
            if measurement.get("scope") == "account" and "value" in measurement:
                reset = quota_reset(self.directory, data)
                observation = (event["t"], measurement["value"], reset)
                unchanged = bool(self.quota) and self.quota[-1][1:] == observation[1:]
                self.quota.append(observation)
                if row["kind"] == "account_observation" and unchanged:
                    event["quiet"] = ["account", measurement["value"], reset]

    def legacy_payload(self, event, row):
        op = event["id"]
        inp = obj(self.value(op, "input"))
        if row["kind"] == "job":
            if inp.get("run") and inp.get("variant"):
                event.setdefault("test", f"{inp['variant']} · {inp['run']}")
            return
        tool = inp.get("tool")
        row["tool"] = tool
        if tool not in ("view", "commit") or row["finish"]["status"] != "succeeded":
            return
        result = obj(obj(self.value(op, "output")).get("result"))
        if result.get("success") is not True:
            return
        for item in result.get("contentItems", []):
            out = obj(decoded(obj(item).get("text")))
            if tool == "view" and isinstance(out.get("queue"), list):
                event.setdefault("queue", {k: out.get(k) for k in ("revision", "queue", "ideas", "lane")})
            if tool == "commit":
                request = obj(decoded(obj(inp.get("arguments")).get("request")))
                order = request.get("queue")
                chosen = out.get("variant")
                if request.get("op") == "decision" and isinstance(order, list) and chosen in order:
                    ideas = {
                        v["variant"]: v
                        for v in request.get("ideas", [])
                        if isinstance(v, dict) and "variant" in v
                    }
                    event.setdefault(
                        "queue",
                        dict(
                            revision=out.get("revision"),
                            queue=[v for v in order if v != chosen],
                            ideas=ideas,
                            lane=chosen,
                        ),
                    )

    def native_usage(self):
        result = defaultdict(list)
        path = self.path.with_name("native.sqlite3")
        if not path.is_file() or path.is_symlink():
            return result
        previous = {}
        invalid = set()
        try:
            with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
                rows = db.execute(
                    """select thread,turn,at,message from source where applied=1
                    and method='thread/tokenUsage/updated' order by seq"""
                )
                for thread, turn, at, message in rows:
                    op = f"turn:{thread}:{turn}"
                    params = json.loads(message)["params"]
                    if params.get("threadId") != thread or params.get("turnId") != turn:
                        invalid.add(op)
                        continue
                    usage = params["tokenUsage"]
                    keys = ("inputTokens", "cachedInputTokens", "outputTokens")
                    total = tuple(usage["total"][k] for k in keys)
                    last = tuple(usage["last"][k] for k in keys)
                    prior = previous.get(thread, (0, 0, 0))
                    if thread in previous and total == prior:
                        continue
                    previous[thread] = total
                    if (
                        any(type(v) is not int or v < 0 for v in last)
                        or tuple(b - a for a, b in zip(prior, total)) != last
                    ):
                        invalid.add(op)
                    elif op in self.ops:
                        result[op].append((timestamp(at).timestamp(), *last))
        except (sqlite3.Error, ValueError, TypeError, KeyError, OSError):
            self.warnings.append("Native usage could not be reconciled. Showing profile coverage.")
            return {}
        return {op: rows for op, rows in result.items() if op not in invalid}

    def replay(self):
        operations = {
            op: {k: r.get(k) for k in ("actor", "stage", "kind", "parent", "tool", "s", "e")}
            | {"status": r["finish"].get("status"), "retry": r["start"]["retry_of"]}
            for op, r in self.ops.items()
        }
        return dict(
            ops=operations,
            events=self.timeline,
            start=self.start,
            end=self.end,
            spend=[[r["t"], r["pp"], r["op"]] for r in self.receipts if r.get("pp") is not None],
            basis=self.basis,
            warnings=self.warnings,
        )
