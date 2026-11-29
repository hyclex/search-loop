"""Serve a local Search Loop profile collection over loopback."""

import argparse
from collections import OrderedDict
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import re
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from threading import Lock
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

from accounting import quota_epochs, statistics
from profile_data import Profile, quota_reset, timestamp
from harness_profile import check_version

STATIC = Path(__file__).resolve().parent / "static"
ASSETS = {
    "/": ("index.html", "text/html"),
    "/viewer.js": ("viewer.js", "text/javascript"),
    "/style.css": ("style.css", "text/css"),
}


class Collection:
    def __init__(self, root):
        self.root = root.resolve()
        self.cache = OrderedDict()
        self.lock = Lock()

    def path(self, key, phase="search"):
        if not key or Path(key).name != key or key in (".", ".."):
            raise ValueError("Unknown campaign")
        if phase == "search":
            path = self.root / key / "search/profile.sqlite3"
        elif re.fullmatch(r"v_[0-9]+", phase):
            path = self.root / key / "compile" / phase / "profile.sqlite3"
        else:
            raise ValueError("Unknown phase")
        if path.resolve() != path or not path.is_file():
            raise ValueError("Unknown campaign")
        return path

    def index(self):
        rows = []
        skipped = 0
        paths = list(self.root.glob("*/search/profile.sqlite3"))
        paths.extend(self.root.glob("*/compile/v_*/profile.sqlite3"))
        for path in paths:
            parts = path.relative_to(self.root).parts
            key = parts[0]
            phase = "search" if len(parts) == 3 else parts[2]
            try:
                path = self.path(key, phase)
                with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
                    db.execute("BEGIN")
                    check_version(db)
                    op, at, raw = db.execute(
                        "select operation_id,at,data from events where phase='start' order by seq limit 1"
                    ).fetchone()
                    data = json.loads(raw)
                    if data["kind"] != "main" or data["parent"] is not None:
                        raise ValueError("Missing Main root")
                    end = db.execute(
                        "select at,json_extract(data,'$.status') from events where operation_id=? and phase='finish'",
                        (op,),
                    ).fetchone()
                    last = (
                        timestamp(end[0]).timestamp()
                        if end
                        else max(timestamp(t).timestamp() for t, in db.execute("select at from events"))
                    )
                    balances = []
                    for t, raw_receipt in db.execute(
                        """select at,data from events
                            where json_extract(data,'$.metrics.weekly_quota_remaining.scope')='account' order by seq"""
                    ):
                        receipt = json.loads(raw_receipt)
                        value = receipt["metrics"]["weekly_quota_remaining"]["value"]
                        balances.append(
                            (
                                timestamp(t),
                                value,
                                quota_reset(path.parents[1] if phase == "search" else path.parent, receipt),
                            )
                        )
                    balances.sort(key=lambda entry: entry[0])
                    deltas = [delta for _, delta in quota_epochs(balances) if delta is not None]
                    net = sum(deltas) if deltas else None
                    rows.append(
                        dict(
                            key=key,
                            phase=phase,
                            name=data["session"],
                            at=at,
                            seconds=max(0, last - timestamp(at).timestamp()),
                            status=end[1] if end else "unfinished",
                            net=net,
                        )
                    )
            except (ValueError, sqlite3.Error, KeyError, TypeError, OSError):
                skipped += 1
        campaigns = {}
        for row in rows:
            campaigns.setdefault(row["key"], []).append(row)
        selected = []
        for phases in campaigns.values():
            phases.sort(
                key=lambda r: (r["phase"] == "search", int(r["phase"][2:]) if r["phase"] != "search" else 0),
                reverse=True,
            )
            selected.append(dict(phases[0], phases=[p["phase"] for p in phases]))
        return dict(rows=sorted(selected, key=lambda r: timestamp(r["at"]), reverse=True), skipped=skipped)

    def api(self, route, q):
        if route == "/api/campaigns":
            return self.index()
        if route == "/api/open":
            phase = q.get("phase")
            if phase is None:
                campaign = next((r for r in self.index()["rows"] if r["key"] == q["campaign"]), None)
                if campaign is None:
                    raise ValueError("Unknown campaign")
                phase = campaign["phase"]
            p = Profile(self.path(q["campaign"], phase))
            with self.lock:
                token = uuid4().hex
                self.cache[token] = p
                if len(self.cache) > 12:
                    self.cache.popitem(last=False)
            return dict(snapshot=token, name=p.name, status=p.status, phase=phase)
        with self.lock:
            p = self.cache.get(q.get("snapshot"))
        if p is None:
            raise ValueError("Snapshot expired. Open the campaign again.")
        if route == "/api/replay":
            return p.replay()
        if route == "/api/stats":
            lo, hi = int(q.get("lo", 0)), int(q.get("hi", 8))
            if not 0 <= lo < hi <= 8:
                raise ValueError("Invalid window")
            return statistics(p, lo, hi)
        if route == "/api/evidence":
            field = q["field"]
            offset = int(q.get("offset", 0))
            if field not in ("input", "output", "model", "settings") or offset < 0:
                raise ValueError("Invalid evidence selection")
            return p.evidence(q["op"], field, 32768, offset)
        raise KeyError("Unknown endpoint")


def handler(collection):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            host = self.headers.get("Host", "").partition(":")[0].lower()
            if host not in ("localhost", "127.0.0.1"):
                self.send_error(403)
                return
            url = urlsplit(self.path)
            try:
                if url.path in ASSETS:
                    name, mime = ASSETS[url.path]
                    data = (STATIC / name).read_bytes()
                else:
                    params = {k: v[0] for k, v in parse_qs(url.query).items()}
                    data = json.dumps(collection.api(url.path, params), allow_nan=False).encode()
                    mime = "application/json"
            except (TypeError, KeyError, ValueError, sqlite3.Error, OSError) as exc:
                data = json.dumps({"error": str(exc)}).encode()
                mime = "application/json"
                self.send_response(400)
            else:
                self.send_response(200)
            self.send_header("Content-Type", mime + "; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header(
                "Content-Security-Policy", "default-src 'self'; object-src 'none'; frame-ancestors 'none'"
            )
            self.end_headers()
            self.wfile.write(data)

    return Handler


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--raw-root", type=Path)
    group.add_argument("--demo", action="store_true")
    parser.add_argument("--port", type=int, default=8766)
    args = parser.parse_args()
    with TemporaryDirectory() as temp:
        root = args.raw_root
        if args.demo:
            from demo import create

            root = Path(temp)
            create(root)
        if not root.is_dir():
            parser.error("Raw root directory does not exist")
        with ThreadingHTTPServer(("127.0.0.1", args.port), handler(Collection(root))) as server:
            print(f"Search Loop viewer at http://127.0.0.1:{server.server_port}", flush=True)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass
