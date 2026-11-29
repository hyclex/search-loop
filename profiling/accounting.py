"""Aggregate comparable receipt units and separately account for elapsed intervals."""

from collections import Counter
from itertools import groupby
from math import isfinite


def metric(row, name, scopes):
    item = row["finish"].get("metrics", {}).get(name, {})
    return item.get("value") if item.get("scope") in scopes else None


def ancestors(profile, row):
    parent = row["parent"]
    while parent:
        yield parent
        parent = profile.ops[parent]["parent"]


def critical(profile):
    """Walk backward through a fully timed, explicitly recorded blocking DAG."""
    terminal = profile.ops[profile.root]["finish"].get("replay", {}).get("terminal")
    if not terminal:
        return [], "Completion dependencies unavailable"
    nodes = {op: r for op, r in profile.ops.items() if "predecessors" in r["start"].get("replay", {})}
    try:
        # Validate all reachable branches, including branches that lost the join.
        pending = list(terminal)
        seen = set()
        while pending:
            op = pending.pop()
            if op in seen:
                continue
            seen.add(op)
            row = nodes[op]
            prev = row["start"]["replay"]["predecessors"]
            boundary = max((nodes[k]["e"] for k in prev), default=profile.start)
            if row["e"] is None or row["e"] <= row["s"] or abs(boundary - row["s"]) > 0.000001:
                raise ValueError
            pending.extend(prev)
        if abs(max(nodes[k]["e"] for k in terminal) - profile.end) > 0.000001:
            raise ValueError
        chain = []
        tied = False
        while terminal:
            last = max(nodes[k]["e"] for k in terminal)
            winners = sorted(k for k in terminal if nodes[k]["e"] == last)
            tied |= len(winners) > 1
            op = winners[0]
            if op in chain:
                raise ValueError
            chain.append(op)
            terminal = nodes[op]["start"]["replay"]["predecessors"]
        return chain, (
            "Tied paths · showing first by operation ID" if tied else "Complete recorded critical path"
        )
    except (KeyError, TypeError, ValueError):
        return [], "Incomplete or inconsistent completion dependencies"


def prepare(profile):
    native = profile.native_usage()
    wrapped = set()
    for op, row in profile.ops.items():
        if row["kind"] in ("model_call", "response_receipt"):
            turns = [
                key
                for key in ancestors(profile, row)
                if profile.ops[key]["kind"] == "agent_turn"
                and profile.ops[key]["actor"] == row["actor"]
                and profile.ops[key]["owner"] == row["owner"]
            ]
            wrapped.update(turns[:1])
    # Use the outer observed invocation of an actor. Include tools and jobs for
    # actors whose host exposes no model turn, excluding the session envelope.
    timed_set = set()
    for op, row in profile.ops.items():
        if op == profile.root or row["kind"] == "account_observation":
            continue
        if not any(
            k in timed_set
            and profile.ops[k]["actor"] == row["actor"]
            and profile.ops[k]["owner"] == row["owner"]
            for k in ancestors(profile, row)
        ):
            timed_set.add(op)
    profile.timed = timed_set
    for op, row in profile.ops.items():
        kind = row["kind"]
        if row["e"] is None:
            continue
        if kind not in ("agent_turn", "model_call", "response_receipt"):
            credit = metric(row, "credits", {"operation"})
            if credit is not None:
                profile.receipts.append(
                    dict(op=op, t=row["e"], basis="credit receipt", tokens=(None,) * 3, credit=credit)
                )
            continue
        scopes = {"operation", "inclusive"} if kind == "agent_turn" else {"operation"}
        tokens = tuple(
            metric(row, n, scopes) for n in ("input_tokens", "cached_input_tokens", "output_tokens")
        )
        credit = metric(row, "credits", {"operation"})
        samples = native.get(op, [])
        if kind == "agent_turn" and op in wrapped:
            # A turn can carry its own attributable receipt even with profiled children.
            if credit is not None:
                profile.receipts.append(
                    dict(op=op, t=row["e"], basis="credit receipt", tokens=(None,) * 3, credit=credit)
                )
            continue
        if samples and all(sum(s[i + 1] for s in samples) == v for i, v in enumerate(tokens)):
            for t, *counts in samples:
                profile.receipts.append(dict(op=op, t=t, basis="response", tokens=counts, credit=None))
            if credit is not None:
                profile.receipts.append(
                    dict(op=op, t=row["e"], basis="credit receipt", tokens=(None,) * 3, credit=credit)
                )
        else:
            profile.receipts.append(
                dict(
                    op=op,
                    t=row["e"],
                    basis={"agent_turn": "turn", "model_call": "request", "response_receipt": "response"}[
                        kind
                    ],
                    tokens=tokens,
                    credit=credit,
                )
            )
    profile.chain, profile.critical_note = critical(profile)
    allocate(profile)


def quota_epochs(observations):
    for _, records in groupby(observations, key=lambda q: q[2]):
        epoch = list(records)
        delta = epoch[0][1] - epoch[-1][1]
        unknown_reset = epoch[0][2] is None and any(b[1] > a[1] for a, b in zip(epoch, epoch[1:]))
        yield epoch, delta if len(epoch) >= 2 and delta >= 0 and not unknown_reset else None


def allocate(profile):
    profile.net = None
    profile.basis = "Weekly estimate unavailable"
    epochs = list(quota_epochs(profile.quota))
    if not epochs:
        return
    rates = profile.ops[profile.root]["start"].get("replay", {}).get("credit_weights", {})
    bases = set()
    allocated = 0
    for i, (epoch, delta) in enumerate(epochs):
        if delta is None:
            bases.add("insufficient same-window quota observations")
            continue
        profile.net = (profile.net or 0) + delta
        if profile.compiler_gaps:
            bases.add("incomplete compiler response coverage")
            continue
        lower = epoch[0][0] if i else float("-inf")
        upper = epoch[-1][0] if i + 1 < len(epochs) else float("inf")
        rows = [
            r
            for r in profile.receipts
            if profile.ops[r["op"]]["owner"] == "search" and lower <= r["t"] <= upper
        ]
        if not rows:
            continue
        credits = {r["op"] for r in rows if r["credit"] is not None}
        if len(epochs) == 1 and all(r["op"] in credits for r in rows):
            basis = "attributable credits"
            weights = [(r, r["credit"]) for r in rows if r["credit"] is not None]
        else:
            rows = [r for r in rows if r["basis"] != "credit receipt"]
            usable = [r for r in rows if r["tokens"][0] is not None and r["tokens"][2] is not None]
            if len(usable) != len(rows) or not usable:
                bases.add("incomplete token coverage")
                continue

            def rate(r):
                return rates.get(str(profile.ops[r["op"]].get("model")))

            weighted = all(
                isinstance(rate(r), list)
                and len(rate(r)) == 3
                and all(type(n) in (int, float) and isfinite(n) and n >= 0 for n in rate(r))
                and r["tokens"][1] is not None
                and r["tokens"][1] <= r["tokens"][0]
                for r in rows
            )
            basis = "recorded model/cache weights" if weighted else "unweighted input + output tokens"
            weights = []
            for r in rows:
                inp, cached, out = r["tokens"]
                if weighted:
                    a, b, c = rate(r)
                    weight = (inp - cached) * a + cached * b + out * c
                else:
                    weight = inp + out
                weights.append((r, weight))
        total = sum(w for _, w in weights)
        if total:
            for r, w in weights:
                r["pp"] = delta * w / total
            allocated += 1
            bases.add(basis)
    detail = ", ".join(sorted(bases)) or "no positive usage weights"
    profile.basis = (
        f"Estimated from account quota · {detail}" if allocated else f"Weekly estimate unavailable · {detail}"
    )


def statistics(profile, lo=0, hi=8):
    a = profile.start + (profile.end - profile.start) * lo / 8
    b = profile.start + (profile.end - profile.start) * hi / 8

    def inside(t):
        t = max(profile.start, min(profile.end, t))
        return a <= t and (t < b or hi == 8)

    def overlap(row):
        return max(0, min(b, row["e"] if row["e"] is not None else profile.end) - max(a, row["s"]))

    groups = {}

    def bucket(key):
        return groups.setdefault(
            key,
            dict(
                count=0,
                units=Counter(),
                input=0,
                output=0,
                ni=0,
                no=0,
                pp=None,
                credits=None,
                time=0,
                critical=0 if profile.chain else None,
                latency=0,
                nlat=0,
                models=set(),
            ),
        )

    def keys(op):
        row = profile.ops[op]
        role = row["owner"], row["actor"]
        tag = row["tag"] or next(
            (profile.ops[k]["tag"] for k in ancestors(profile, row) if profile.ops[k]["tag"]), None
        )
        return (role, None), (role, tag or row.get("tool") or row["stage"])

    for op, row in profile.ops.items():
        if overlap(row) > 0 or inside(row["s"]):
            for key in keys(op):
                record = bucket(key)
                if row.get("model"):
                    record["models"].add(f"{row['model']} / {row.get('effort') or 'unknown effort'}")
    for r in profile.receipts:
        if not inside(r["t"]):
            continue
        for key in keys(r["op"]):
            group = bucket(key)
            if r["basis"] != "credit receipt":
                group["count"] += 1
                group["units"][r["basis"]] += 1
            for name, index, n in (("input", 0, "ni"), ("output", 2, "no")):
                if r["tokens"][index] is not None:
                    group[name] += r["tokens"][index]
                    group[n] += 1
            for name, val in (("pp", r.get("pp")), ("credits", r["credit"])):
                if val is not None:
                    group[name] = (group[name] or 0) + val
            if r["basis"] == "request":
                row = profile.ops[r["op"]]
                group["latency"] += row["e"] - row["s"]
                group["nlat"] += 1
    for name, ops in (("time", profile.timed), ("critical", profile.chain)):
        for op in ops:
            seconds = overlap(profile.ops[op])
            if seconds:
                for key in keys(op):
                    bucket(key)[name] += seconds

    def display(key, group):
        role, tag = key
        return dict(group, models=sorted(group["models"]), owner=role[0], actor=role[1], tag=tag)

    rows = [display(key, group) for key, group in groups.items() if key[1] is None]

    def rank(group):
        return (
            group["pp"] is None,
            -(group["pp"] or 0),
            group["credits"] is None,
            -(group["credits"] or 0),
            -group["count"],
            group["actor"],
        )

    rows.sort(key=rank)
    top = [
        group
        for group in rows
        if group["owner"] == "search" and (group["pp"] is not None or group["credits"] is not None)
    ][:3]
    details = [
        [
            display(k, group)
            for k, group in groups.items()
            if k[0] == ("search", t["actor"]) and k[1] is not None
        ]
        for t in top
    ]
    return dict(
        rows=rows,
        details=[sorted(group, key=rank) for group in details],
        basis=profile.basis,
        net=profile.net,
        critical=profile.critical_note,
        warnings=profile.warnings,
        window=[a, b],
    )
