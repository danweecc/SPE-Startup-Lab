"""Extract GP-relative timer reloads from stock interrupt routines."""

import csv
import re
import sys
from pathlib import Path

from core_matrix import jobs
from fw import dis


def report(root, out):
    with out.open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow("build cpu IC entry reload store GP_offset timer_stores".split())
        for _, n, m, p in jobs(root):
            for side, b, count in (("M", m, 1), ("P", p, 4)):
                z = dis(b)

                def span(v):
                    start = int(z[0x200 + 32 * v].split()[1], 0) & 0x7FFFF
                    end = next(
                        a
                        for a in range(start, start + 0x5000, 4)
                        if z.get(a, "").startswith("eret")
                    )
                    return range(start, end, 4)

                timer = span(0)
                for i in range(1, count + 1):
                    s = span(1 + i * 4)
                    found = []
                    for k in s:
                        ins = z.get(k, "")
                        match = re.match(r"sh (\$\w+), (.*\(\$gp\))", ins)
                        if not match:
                            continue
                        reg, key = match.groups()
                        for a in range(k - 4, k - 24, -4):
                            if z.get(a, "").startswith("addiu " + reg + ", $zero, "):
                                value = int(z[a].split()[-1], 0)
                                stores = " ".join(
                                    hex(j)
                                    for j in timer
                                    if z[j].startswith("sh ") and z[j].endswith(key)
                                )
                                found.append([value, hex(k), key.split("(")[0], stores])
                                break
                    if len(found) != 1:
                        raise ValueError((n, side, i, found))
                    w.writerow([n, side, i, hex(s.start), *found[0]])


if __name__ == "__main__":
    report(*map(Path, sys.argv[1:]))
