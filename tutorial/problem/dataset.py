"""Load the pinned Internet Topology Zoo subset. Run this file once to fill the cache."""

import argparse
from collections import Counter
import hashlib
from pathlib import Path
from tempfile import NamedTemporaryFile
import tomllib
from urllib.request import urlopen
from xml.etree import ElementTree


HERE = Path(__file__).resolve().parent
CACHE = HERE / "cache"
with (HERE / "graphs.toml").open("rb") as stream:
    MANIFEST = tomllib.load(stream)
SPLITS = ("development", "confirmation")
NS = "{http://graphml.graphdrawing.org/xmlns}"


def graphml_bytes(name, expected, cache, *, download):
    path = cache / f"{name}.graphml"
    if path.is_file():
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() == expected:
            return data
    if not download:
        raise ValueError(f"Missing or corrupt {path}. Run dataset.py to prepare the cache.")
    url = f"{MANIFEST['repository']}/{MANIFEST['revision']}/graphml/{name}.graphml"
    with urlopen(url, timeout=30) as response:
        data = response.read()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f"SHA-256 mismatch for {name} from {url}")
    cache.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=cache, delete=False) as tmp:
        staged = Path(tmp.name)
        try:
            tmp.write(data)
            tmp.flush()
            staged.replace(path)
        finally:
            staged.unlink(missing_ok=True)
    return data


def parse_graphml(data):
    graph = ElementTree.fromstring(data).find(NS + "graph")
    if graph is None or graph.get("edgedefault") != "undirected":
        raise ValueError("expected an undirected GraphML graph")
    nodes = sorted((node.attrib["id"] for node in graph.findall(NS + "node")), key=int)
    indices = {vertex: i for i, vertex in enumerate(nodes)}
    weights = Counter()
    for edge in graph.findall(NS + "edge"):
        a = indices[edge.attrib["source"]]
        b = indices[edge.attrib["target"]]
        if a != b:
            weights[min(a, b), max(a, b)] += 1
    return len(nodes), [(a, b, weights[a, b]) for a, b in sorted(weights)]


def load_graph(name, split, cache=CACHE, *, download=True):
    data = graphml_bytes(name, MANIFEST[split][name], cache, download=download)
    return parse_graphml(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=CACHE)
    args = parser.parse_args()
    for split in SPLITS:
        for name in MANIFEST[split]:
            load_graph(name, split, args.cache)
    print(f"Verified 12 GraphML files in {args.cache}")
