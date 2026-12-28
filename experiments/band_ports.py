"""Isolate the stock parallel band-data inputs and the SPI 04 receive word."""

import csv
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from core_matrix import jobs
from fw import dis
from port_sweep import Observer
from rx28 import configured


def run(job):
    _, name, b, pb = job
    r = configured(job, cat=True, tuner=True)
    m, p = r.m, r.p
    obs = Observer(p, pb)
    with open((Path(__file__).resolve().parents[1] / "evidence" / ("cat-saves.csv"))) as f:
        example = next(
            (
                x["block"]
                for x in csv.DictReader(f)
                if x["file"] == name
                and (x["radio"] == "BAND DATA" or x["model"] == "BAND-DATA")
            ),
            "020e0003030003030303ffffffffffffffffffffffffff024d0001",
        )
    for base in (0x8029, 0x8044):
        m.ee[base : base + 27] = bytes.fromhex(example)
    rows = []
    with r.cores(False):
        m.adc[5] = p.adc[0] = p.adc[8] = 75
        for label, ms, code in [
            ("parallel1", 3200, 0x53),
            ("parallel2", 1100, 0x35),
            ("select2", 1200, 0x45),
        ]:
            p.port[4] = code
            if label == "select2":
                r.press(1)
            r.advance(r.time + ms)
            for k, n in obs.flush().items():
                rows.append([name, "P", label, *k, n])
        images = []
        for v in (2500, 7500, 10000):
            m.spi.clear()
            m.spi.append((4 << 26) | v)
            m.flag(0x81040, 128)
            r.step()
            images.append(m.u.mem_read(0, 8192))
    z = dis(b)
    gp = 65536 + int(z[0x102C].split()[-1], 0)
    matches = [
        i
        for i in range(0, 8192, 2)
        if [int.from_bytes(buf[i : i + 2], "little") for buf in images]
        == [v & (1023 if name.endswith("pk1") else 65535) for v in (2500, 7500, 10000)]
    ]
    refs = []
    for addr in matches:
        refs.extend(
            f"{s.split()[0]}@{k:X}"
            for k, s in z.items()
            if f", {hex(addr - gp)}($gp)" in s
        )
    return rows, [
        name,
        example[:4],
        10 if name.endswith("pk1") else 16,
        sum(x[-1] for x in rows if x[3] == "E"),
        " ".join(map(hex, matches)),
        " ".join(refs),
    ]


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    out = Path(sys.argv[2])
    with (
        ProcessPoolExecutor(4) as pool,
        open(out / "band-events.csv", "w", newline="") as f,
        open(out / "peer04.csv", "w", newline="") as g,
    ):
        a, b = [csv.writer(h, lineterminator="\n") for h in (f, g)]
        a.writerow("build cpu phase bank offset bytes pc ra reads".split())
        b.writerow("build selector bits PORTE_reads matched_RAM GP_refs".split())
        for events, row in pool.map(run, jobs(Path(sys.argv[1]))):
            a.writerows(events)
            b.writerow(row)
            f.flush()
            g.flush()
