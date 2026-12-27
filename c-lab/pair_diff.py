"""Offline paired replay. Only the vendor pass needs the private image directory."""

from unified import Unified, new_workspace, transaction, catalog, Path
from settings import create
from settings_lab import jobs, configured
from cat_compare import response
from tempfile import TemporaryDirectory
from concurrent.futures import ProcessPoolExecutor
import csv, sys, json

events = [
    ("cat7140", 7140, 500),
    ("cat7160", 7160, 450),
    ("cat14050", 14050, 500),
    ("hold14040", 14040, 350),
    ("exit14038", 14038, 350),
    ("ant", 4, 500),
    ("operate", 13, 560),
    ("ptt", True, 350),
    ("keyed7100", 7100, 450),
    ("release", False, 500),
    ("level", 11, 550),
    ("standby", 13, 500),
    ("protect", "trip", 250),
]


def run(job):
    i = job[0]
    original = len(job) > 1
    with TemporaryDirectory() as d:
        path = Path(d) / "a.db"
        new_workspace(path, i)
        img = bytearray(transaction(path)[2])
        for slot in range(40, 95):
            a = 0x10400 + slot * 3
            img[a : a + 3] = bytes([slot, 100 + slot, 0])
        if original:
            r = configured(job, True, True)
            r.m.ee[:] = img
            r.advance(2200)
        else:
            path = Path(d) / "copy.db"
            create(path, i, bytes(img))
            r = Unified(path, True)
            r.advance(100)
        m = r.m

        def wires():
            return [m.i2c.word(x) for x in (32, 33, 34)]

        def packet(k):
            r.send(bytes([85, 85, 85, 1, k, k]))

        rows = []
        data = None
        for label, event, duration in events:
            prev = bytes(m.ee)
            if type(event) == bool:
                if original:
                    r.setptt(int(event))
                else:
                    r.p.port[5] = 0 if event else 4096
            elif event == "trip":
                m.port[0] = m.port.get(0, 65535) & ~0xC000
            elif event > 100:
                data = response("ICOM", event)
                if original:
                    r.send(data, 1, True)
                else:
                    r.p.rx[1].extend(data)
            elif label == "operate" and rows[-1]["fields"][2:3] == ["O"]:
                pass  # already in OPERATE
            else:
                packet(event)
            trace = [[0, wires()]]
            n = len(m.tx[1])
            for k in range(2 * duration):
                if data and k and k % 400 == 0:
                    if original:
                        r.send(data, 1, True)
                    else:
                        r.p.rx[1].extend(data)
                if k == 2 * (duration - 110):
                    n = len(m.tx[1])
                    packet(144)
                r.step()
                w = wires()
                if w != trace[-1][1]:
                    trace.append([(k + 1) / 2, w])
            raw = bytes(m.tx[1][n:])
            start = raw.rfind(b"\xaa\xaa\xaaC")
            pkt = raw[start : start + 76] if start >= 0 else b""
            valid = len(pkt) == 76 and sum(pkt[4:71]) == int.from_bytes(
                pkt[71:73], "little"
            )
            fields = pkt[4:71].decode("ascii", "replace").split(",") if valid else []
            changes = (
                [hex(a) for a, (x, y) in enumerate(zip(prev, m.ee)) if x != y]
                if prev != m.ee
                else []
            )
            rows.append(
                dict(
                    id=i,
                    build=catalog()[i]["name"],
                    event=label,
                    fields=fields,
                    relays=m.i2c.decode(),
                    trace=trace,
                    changed=changes,
                    lcd=[s.rstrip() for s in m.screen()],
                    mode=None if original else r.mode,
                )
            )
        return rows


def compare(directory):
    def read(name):
        return [json.loads(s) for s in (directory / name).read_text().splitlines()]

    a, b = read("vendor.jsonl"), read("replacement.jsonl")
    with (directory / "comparison.csv").open("w", newline="") as out:
        w = csv.writer(out)
        w.writerow(
            "id build event valid mode tx input band antenna power alarm LC raw_end trace lcd changed original_changes replacement_changes".split()
        )
        for x, y in zip(a, b, strict=True):
            assert (x["id"], x["event"]) == (y["id"], y["event"])
            f, g = x["fields"], y["fields"]
            ok = min(len(f), len(g)) >= 20

            def match(i):
                return int(f[i] == g[i]) if ok else ""

            w.writerow(
                [
                    x["id"],
                    x["build"],
                    x["event"],
                    int(ok),
                    *[match(i) for i in (2, 3, 5, 6, 7, 9, 19)],
                    int(
                        all(
                            x["relays"][k] == y["relays"][k]
                            for k in ("L", "C", "C_IN", "C_OUT")
                        )
                    ),
                    int(x["trace"][-1][1] == y["trace"][-1][1]),
                    int(x["trace"] == y["trace"]),
                    int(x["lcd"] == y["lcd"]),
                    int(x["changed"] == y["changed"]),
                    len(x["changed"]),
                    len(y["changed"]),
                ]
            )


if __name__ == "__main__":
    src, directory, workers = sys.argv[1:]
    d = Path(directory)
    d.mkdir(exist_ok=True, parents=True)
    if src == "compare":
        compare(d)
    else:
        stock = src != "-"
        tasks = jobs(Path(src)) if stock else [(i,) for i in range(len(catalog()))]
        with (
            ProcessPoolExecutor(int(workers)) as pool,
            (d / ("vendor.jsonl" if stock else "replacement.jsonl")).open("w") as out,
        ):
            for rows in pool.map(run, tasks):
                for row in rows:
                    print(json.dumps(row), file=out)
                out.flush()
