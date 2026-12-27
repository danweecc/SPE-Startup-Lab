"""Standalone local report from paired replay outputs. Contains no firmware images."""

import json, csv, sys
from pathlib import Path


def render(directory):
    d = Path(directory)

    def read(name):
        return [json.loads(s) for s in (d / name).read_text().splitlines()]

    a, b = read("vendor.jsonl"), read("replacement.jsonl")
    with (d / "comparison.csv").open() as inp:
        checks = list(csv.DictReader(inp))
    with (d / "edges.csv").open() as inp:
        edges = list(csv.reader(inp))
    n = len(a) // 13
    if n == 0 or len(a) != 13 * n or len(edges) != 1 + 2 * n:
        raise ValueError("incomplete sweep or comparison")
    pairs = []
    for x, y, z in zip(a, b, checks, strict=True):
        assert (
            x["id"] == y["id"] == int(z["id"])
            and x["event"] == y["event"] == z["event"]
        )
        pairs.append([x, y, z])
    if len(b) != len(a) or len(checks) != len(a):
        raise ValueError("paired lengths differ")
    for j in range(n):
        if (
            int(edges[j + 1][0]) != a[13 * j]["id"]
            or edges[j + 1][0] != edges[j + 1 + n][0]
        ):
            raise ValueError("profile order mismatch")
    with (d / "protocol.csv").open() as inp:
        protocol = list(csv.DictReader(inp))
    if any(
        sum(r["build"] == a[13 * j]["build"] for r in protocol) != 7 for j in range(n)
    ):
        raise ValueError("missing wire observations")
    payload = json.dumps([pairs, edges, protocol], separators=(",", ":")).replace(
        "<", "\\u003c"
    )
    html = Path(__file__).with_name("replay_report.html").read_text(encoding="utf8")
    (d / "index.html").write_text(html.replace("/*DATA*/", payload), encoding="utf8")


if __name__ == "__main__":
    render(sys.argv[1])
