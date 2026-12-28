"""Isolate the state-zero comparison on RAM from each virtual boot."""

from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import sys, csv, os
from matrix import CPU, dis
from rx28 import fixture
from flash import catalog, load
from unicorn.mips_const import UC_MIPS_REG_0, UC_MIPS_REG_SP


def probe(task):
    j, path, ids = task
    a, b = load(path)
    job = j["id"], j["name"], a, b
    d = dis(a)
    k = next(k for k, s in d.items() if s.endswith(", 0x15e"))
    g = (
        k - 4
        if d[k].startswith("slti")
        else next(
            p
            for p in range(k, k + 660, 4)
            if d[p].startswith("lhu")
            and d[p + 4].startswith("sltu")
            and "$a1" in d[p + 4]
        )
    )
    gp = 65536 + int(d[0x102C].split()[-1], 0)
    off = gp + int(d[g].split(", ")[1].split("(")[0], 0)
    targets = {int(s[4:], 0) & 0x3FFFF for s in d.values() if s.startswith("jal ")}
    entry = max(t for t in targets if g - 600 < t < g)
    reg = (
        int.from_bytes(a[g + 4 : g + 8], "little")
        >> (16 if d[g + 4].startswith("sltiu") else 11)
    ) & 31
    c = CPU(a, d)
    rows = []
    address = 0xB3 if j["name"].endswith(".pk1") else 0x9C
    seen = set()
    for identity in [None, *sorted(ids)]:
        if identity in seen:
            continue
        r = fixture(job, True, True, identity=identity)
        m = r.m
        if m.ee[address] in seen:
            continue
        seen.add(m.ee[address])
        if identity is not None and "Standby" not in "".join(m.screen()):
            raise ValueError((j["name"], identity, m.screen()))
        boot = bytes(m.u.mem_read(0, 8192))
        values = []
        for v in (349, 350, 499, 500):
            c.u.mem_write(0, boot)
            c.put(m.rf["state"], 0, 1)
            c.put(m.rf["enable"], 1, 1)
            c.put(off, v, 2)
            c.u.reg_write(UC_MIPS_REG_SP, 0xA0007000)
            c.run(entry, g + 8)
            values.append(c.u.reg_read(UC_MIPS_REG_0 + reg))
        if values not in ([1, 0, 0, 0], [1, 1, 1, 0]):
            raise ValueError(job[:2], values)
        rows.append(
            dict(
                build=j["name"],
                identity=m.ee[address],
                default=int(identity is None),
                entry=hex(entry),
                compare=hex(g),
                ram=hex(off),
                limit=500 if values[1] else 350,
                accept="".join(map(str, values)),
            )
        )
    return rows


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    fw, out = map(Path, sys.argv[1:])
    paths = {p.name: p for p in fw.rglob("*.pk?")}
    ids = {}
    for line in (
        Path(__file__)
        .resolve().parents[1].joinpath("docs/history-timeline.md")
        .read_text(encoding="utf8")
        .splitlines()
    ):
        if line.startswith("| ") and ".pk" in line:
            name, values = line.split("|")[1:3]
            ids[name.strip()] = set(map(int, values.split()))
    with ProcessPoolExecutor(10) as pool, out.open("w", newline="") as stream:
        for i, rows in enumerate(
            pool.map(probe, [(j, paths[j["name"]], ids[j["name"]]) for j in catalog()])
        ):
            if not i:
                w = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
                w.writeheader()
            w.writerows(rows)
            stream.flush()
