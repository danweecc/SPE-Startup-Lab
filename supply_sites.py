"""Cross-reference LAT store candidates with actual monitored edges."""

import csv
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from core_matrix import jobs
from fw import dis


def find(job):
    result = []
    for processor, buf, ports in [
        ("M", job[2], {0x6160: "RF1", 0x6020: "RA7"}),
        ("P", job[3], {0x6160: "RF0", 0x61A0: "RG"}),
    ]:
        z = dis(buf)
        targets = {}
        for k, v in z.items():
            if v.startswith(("jal 0x", "j 0x")):
                targets.setdefault(int(v.split()[1], 16) & 0x7FFFF, []).append(k)
        for k, v in z.items():
            m = re.match(r"sw .*?, (0x[0-9a-f]+)\((.*?)\)", v)
            if not m:
                continue
            addr = int(m[1], 16)
            if addr & ~15 not in ports:
                continue
            base = next(
                (
                    z[j].split(", ")[-1]
                    for j in range(k - 4, k - 132, -4)
                    if z.get(j, "").startswith("lui " + m[2] + ", ")
                ),
                None,
            )
            if base == "0xbf80":
                continue
            entry = max(
                (j for j in range(k, k - 128, -4) if j in targets), default=None
            )
            result.append(
                [
                    job[1],
                    processor,
                    ports[addr & ~15],
                    f"{k:X}",
                    base or "unknown",
                    ("LAT", "CLR", "SET", "INV")[(addr & 15) // 4],
                    f"{entry:X}" if entry else "",
                    " ".join(f"{x:X}" for x in targets.get(entry, [])),
                ]
            )
    return result


if __name__ == "__main__":
    d = Path(sys.argv[2])
    seen = {}
    for filename in ("supply", "paths", "tune-edges", "released"):
        with (d / (filename + ".csv")).open() as f:
            for v in csv.DictReader(f):
                for col, data in v.items():
                    if not col.startswith(("edges", "tune_edges", "off_edges")):
                        continue
                    for pin, site in re.findall(
                        r":(RF0|RF1|RA7|RG)=\d@([A-F0-9]+)", data
                    ):
                        seen.setdefault((v["build"], pin, site), set()).add(
                            v.get(
                                "stage", col if filename == "tune-edges" else "released"
                            )
                        )
    with ProcessPoolExecutor(5) as pool, open(sys.argv[3], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "build cpu pin_or_group offset nearby_lui access nearby_target direct_refs observed".split()
        )
        for rows in pool.map(find, jobs(Path(sys.argv[1]))):
            for a in rows:
                w.writerow([*a, " ".join(sorted(seen.pop((a[0], a[2], a[3]), [])))])
        for (n, p, k), phases in seen.items():
            w.writerow(
                [
                    n,
                    "P" if p in ("RF0", "RG") else "M",
                    p,
                    k,
                    "unresolved",
                    "",
                    "",
                    "",
                    " ".join(sorted(phases)),
                ]
            )
        print("dynamic sites outside matcher", len(seen))
