"""An offline fork/join trace with queue history and quota observations."""

from datetime import datetime, timedelta, timezone
from harness_profile import Recorder


def create(directory):
    path = directory / "parallel-search/search/profile.sqlite3"
    path.parent.mkdir(parents=True)
    db = Recorder(path)

    def at(n):
        return (datetime(2026, 1, 1, tzinfo=timezone.utc) + timedelta(seconds=n)).isoformat()

    def start(op, t, kind, actor="Main", parent="root", payload=None, **extra):
        db.start(
            op,
            at(t),
            session="Parallel search · offline demo",
            crew="demo",
            plan="example",
            actor=actor,
            stage="development",
            kind=kind,
            parent=parent,
            retry_of=None,
            source="demo",
            owner="search",
            input={"inline": payload},
            **extra,
        )

    def finish(op, t, out=None, metrics=None, **extra):
        db.finish(op, at(t), status="succeeded", output={"inline": out}, metrics=metrics or {}, **extra)

    start("root", 0, "main", parent=None, replay={"credit_weights": {"demo-model": [1, 0.2, 4]}})

    def quota(op, t, balance):
        start(op, t, "account_observation", "Account")
        finish(
            op,
            t,
            metrics={"weekly_quota_remaining": {"scope": "account", "unit": "percent", "value": balance}},
            replay={"weekly_reset": "demo-week"},
        )

    quota("initial", 0, 90)
    ideas = {
        "flip": {"hypothesis": "A single flip improves the baseline."},
        "pair": {"hypothesis": "Test paired flips."},
    }
    start("enqueue", 0, "queue_commit")
    finish(
        "enqueue",
        0,
        replay={"queue": {"revision": 1, "queue": ["flip", "pair"], "ideas": ideas, "lane": None}},
    )
    for op, actor in (("flip", "Planner"), ("pair", "Executor")):
        start(
            op,
            0,
            "model_call",
            actor,
            payload={"idea": op},
            model={"inline": "demo-model"},
            settings={"inline": {"effort": "low"}},
            replay={"function": "Evaluate candidate", "predecessors": []},
        )
    for n in (1, 2):
        op = f"poll-{n}"
        start(op, n, "wait", replay={"wait_target": "pair"})
        finish(op, n + 0.1, "pending", replay={"unchanged": True})
    for op, t, n in (("flip", 6, 150), ("pair", 10, 350)):
        usage = {
            k: {"scope": "operation", "unit": "tokens", "value": v}
            for k, v in (("input_tokens", n), ("cached_input_tokens", 50), ("output_tokens", 25))
        }
        usage.update(
            credits={"unavailable": "Demo has account readings"}, provider_charge={"unavailable": "Offline"}
        )
        finish(op, t, "Evaluation complete", metrics=usage, replay={"test": op})
        start("commit-" + op, t, "queue_commit")
        finish(
            "commit-" + op,
            t,
            replay={
                "queue": {"revision": t, "queue": ["pair"] if t == 6 else [], "ideas": ideas, "lane": None}
            },
        )
    quota("final", 10, 88)
    finish("root", 10, "Both candidates evaluated", replay={"terminal": ["flip", "pair"]})
