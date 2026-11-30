"""Record and replay the Main harness profile. See auto_search_design.md."""

import argparse
from contextlib import closing
from datetime import datetime, timedelta
import json
import math
from pathlib import Path
import sqlite3


VERSION = 1
SCHEMA = """
CREATE TABLE events (
    seq INTEGER PRIMARY KEY,
    operation_id TEXT NOT NULL,
    phase TEXT NOT NULL,
    at TEXT NOT NULL,
    data TEXT NOT NULL,
    UNIQUE (operation_id, phase)
)
"""
MODEL_KINDS = {"agent_turn", "model_call"}
MODEL_METRICS = {"input_tokens", "output_tokens", "credits", "provider_charge"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def timestamp(value):
    require(nonempty(value), "missing UTC timestamp")
    if value.endswith("Z"):
        value = value[:-1] + "+00:00"
    instant = datetime.fromisoformat(value)
    require(instant.utcoffset() == timedelta(0), "expected a UTC timestamp")
    return instant


def evidence(item):
    require(isinstance(item, dict), "expected an evidence object")
    forms = {"inline", "ref", "unavailable"} & item.keys()
    require(len(forms) == 1, "choose one of inline, ref or unavailable")
    if "inline" not in forms:
        key = next(iter(forms))
        require(nonempty(item[key]), f"empty {key}")


def check_replay(data, phase):
    """Validate the optional v1 navigation and dependency evidence."""
    if "replay" not in data:
        return
    meta = data["replay"]
    require(isinstance(meta, dict), "invalid replay metadata")
    for name in (("function", "wait_target") if phase == "start" else ("test",)):
        if name in meta:
            require(nonempty(meta[name]), f"invalid replay {name}")
    links = "predecessors" if phase == "start" else "terminal"
    if links in meta:
        ids = meta[links]
        require(isinstance(ids, list) and all(nonempty(i) for i in ids)
                and len(set(ids)) == len(ids), f"invalid {links}")
    if phase == "start" and "credit_weights" in meta:
        weights = meta["credit_weights"]
        require(isinstance(weights, dict) and all(nonempty(model) and isinstance(rates, list)
                and len(rates) == 3 and all(type(r) in (float, int) and math.isfinite(r)
                and r >= 0 for r in rates) for model, rates in weights.items()), "invalid credit weights")
    if phase == "finish" and "unchanged" in meta:
        require(type(meta["unchanged"]) is bool, "invalid wait outcome")
    if phase == "finish" and "queue" in meta:
        snapshot = meta["queue"]
        require(isinstance(snapshot, dict) and "revision" in snapshot, "missing queue revision")
        ids = snapshot.get("queue")
        require(isinstance(ids, list) and all(nonempty(i) for i in ids)
                and len(set(ids)) == len(ids), "invalid ordered queue")
        require(isinstance(snapshot.get("ideas"), dict), "missing idea details")


def check_start(data):
    check_replay(data, "start")
    for key in ("session", "crew", "plan", "actor", "stage", "kind", "source"):
        require(nonempty(data.get(key)), f"missing {key}")
    require(data.get("owner") in ("search", "candidate"), "invalid cost owner")
    for key in ("parent", "retry_of"):
        require(key in data and (data[key] is None or nonempty(data[key])), f"invalid {key}")
    evidence(data.get("input"))
    if data["kind"] in MODEL_KINDS:
        evidence(data.get("model"))
        evidence(data.get("settings"))


def check_finish(data, start):
    check_replay(data, "finish")
    require(data.get("status") in ("succeeded", "failed", "cancelled"), "invalid outcome")
    evidence(data.get("output"))
    metrics = data.get("metrics")
    require(isinstance(metrics, dict), "expected a metrics object")
    if start["kind"] in MODEL_KINDS:
        require(MODEL_METRICS <= metrics.keys(), "missing model usage or unknown reason")
    for name, item in metrics.items():
        require(isinstance(item, dict), f"invalid measurement {name}")
        if "unavailable" in item:
            require(nonempty(item["unavailable"]) and "value" not in item, f"invalid unknown {name}")
            continue
        value = item.get("value")
        require(type(value) in (float, int) and value >= 0, f"invalid {name}")
        if isinstance(value, float):
            require(math.isfinite(value), f"invalid {name}")
        require(nonempty(item.get("unit")), f"missing unit for {name}")
        require(item.get("scope") in ("operation", "inclusive", "account"), f"invalid scope for {name}")
        if name in ("input_tokens", "output_tokens", "cached_input_tokens"):
            require(type(value) is int and item["unit"] == "tokens", f"invalid {name} unit or count")
        if name == "credits":
            require(item["unit"] == "credits", "expected credits")
        if name == "provider_charge":
            currency = item["unit"]
            require(len(currency) == 3 and currency.isascii() and currency.isalpha()
                    and currency.isupper(), "expected a three-letter currency code")
        if name == "weekly_quota_remaining":
            require(item["scope"] == "account" and item["unit"] == "percent" and value <= 100,
                    "expected account-level quota percentage")


def check_event(operation_id, phase, at, data, lookup, root):
    require(nonempty(operation_id) and isinstance(data, dict), "invalid operation or data")
    instant = timestamp(at)
    if phase == "start":
        check_start(data)
        parent = data["parent"]
        if parent is None:
            require(root is None and data["kind"] == "main" and data["retry_of"] is None,
                    "expected one Main root")
        else:
            prior = lookup(parent)
            require(prior and prior[1]["session"] == data["session"], "missing parent or wrong session")
        retry = data["retry_of"]
        if retry is not None:
            prior = lookup(retry)
            require(prior and prior[1]["parent"] == parent, "retry needs a prior sibling attempt")
    else:
        require(phase == "finish", "invalid event phase")
        prior = lookup(operation_id)
        require(prior is not None, "finish without start")
        require(instant >= timestamp(prior[0]), "finish precedes start")
        check_finish(data, prior[1])


def check_version(db):
    version, = db.execute("PRAGMA user_version").fetchone()
    require(version == VERSION, f"unsupported profile version {version}")


class Recorder:
    """Each call commits one event before returning. Supply stable IDs and observed times."""

    def __init__(self, path):
        self.path = Path(path)
        with closing(sqlite3.connect(self.path, timeout=30)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if (db.execute("PRAGMA user_version").fetchone() == (0,) and
                    db.execute("SELECT 1 FROM sqlite_master LIMIT 1").fetchone() is None):
                db.execute(SCHEMA)
                db.execute(f"PRAGMA user_version = {VERSION}")
            check_version(db)

    def start(self, operation_id, at, **data):
        self._record(operation_id, "start", at, data)

    def finish(self, operation_id, at, **data):
        self._record(operation_id, "finish", at, data)

    def _record(self, operation_id, phase, at, data):
        encoded = json.dumps(data, sort_keys=True, allow_nan=False)
        with closing(sqlite3.connect(self.path, timeout=30)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            check_version(db)
            old = db.execute("SELECT at, data FROM events WHERE operation_id=? AND phase=?",
                             (operation_id, phase)).fetchone()
            if old:
                require(old[0] == at and json.dumps(json.loads(old[1]), sort_keys=True) == encoded,
                        "conflicting redelivery")
                return

            def lookup(key):
                row = db.execute("SELECT at, data FROM events WHERE operation_id=? AND phase='start'",
                                 (key,)).fetchone()
                return (row[0], json.loads(row[1])) if row else None

            root = db.execute("SELECT operation_id FROM events ORDER BY seq LIMIT 1").fetchone()
            check_event(operation_id, phase, at, data, lookup, root)
            db.execute("INSERT INTO events(operation_id,phase,at,data) VALUES(?,?,?,?)",
                       (operation_id, phase, at, encoded))


def events(path):
    """Yield committed events in observation order from one read-only snapshot."""
    uri = Path(path).resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.execute("BEGIN")
        yield from snapshot_events(db)


def snapshot_events(db):
    """Read v1 events from the caller's SQLite snapshot."""
    check_version(db)
    for seq, op, phase, at, raw in db.execute(
            "SELECT seq,operation_id,phase,at,data FROM events ORDER BY seq"):
        yield dict(seq=seq, operation_id=op, phase=phase, at=at, data=json.loads(raw))


def validate(path):
    starts, finished = {}, set()
    root = None
    for event in events(path):
        op, phase, at, data = (event[k] for k in ("operation_id", "phase", "at", "data"))
        try:
            check_event(op, phase, at, data, starts.get, root)
            if phase == "start":
                require(op not in starts, "duplicate start")
                # Validation needs lineage and kind throughout replay, even for late receipts.
                starts[op] = (at, {k: data[k] for k in ("kind", "parent", "session")})
                if root is None:
                    root = op
            else:
                require(op not in finished, "duplicate finish")
                finished.add(op)
        except ValueError as exc:
            raise ValueError(f"event {event['seq']} ({op}): {exc}") from exc
    require(root is not None, "empty profile")
    return {"operations": len(starts), "unfinished": len(starts) - len(finished)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["validate"])
    parser.add_argument("profile", type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(validate(args.profile)))
    except (ValueError, sqlite3.Error) as error:
        parser.exit(1, f"Invalid profile: {error}\n")
