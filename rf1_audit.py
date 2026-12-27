"""Classify CPU1 LATF stores, direct references and simulated IPC settings."""

import csv
import os
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from continuous import IO
from core_matrix import jobs
from fw import dis
from rx28 import configured


def audit(job):
    n = job[1]
    r = configured(job, tuner=True)
    with r.cores(False):
        r.advance(2800)

    def ipc(v):
        b = (r.m.c.get(IO + 0x81090 + 16 * (v // 4)) >> (8 * (v % 4))) & 31
        return f"{b >> 2}.{b & 3}"

    z = dis(job[2])
    with open("hardware/supply-sites.csv") as f:
        sites = {
            int(x["offset"], 16): x
            for x in csv.DictReader(f)
            if x["build"] == n and x["pin_or_group"] == "RF1"
        }
    data = []
    for k, v in z.items():
        if not re.match(r"sw .*?, 0x616[048c]\(", v):
            continue
        row = sites.get(k, {})
        src = v.split()[1].strip(",")

        def assignment(reg, start):
            for j in range(start - 4, start - 144, -4):
                op = z.get(j, "")
                if (
                    op.startswith(
                        (
                            "lw ",
                            "lhu ",
                            "lbu ",
                            "li ",
                            "addiu ",
                            "ori ",
                            "and ",
                            "move ",
                            "or ",
                            "ins ",
                            "ext ",
                            "lui ",
                        )
                    )
                    and op.split()[1] == reg + ","
                ):
                    return j, op
            return 0, ""

        j, op = assignment(src, k)
        why = "inspect"
        if op.startswith("ori ") and op.endswith((", 2", ", 3")):
            why = "withdraw"
        if op.startswith("ori ") and op.endswith(", 1"):
            why = "other bit"
        if op.startswith("and "):
            mask = assignment(op.split()[-1], j)[1]
            if mask.endswith(", -3"):
                why = "restore"
            if mask.endswith((", -2", ", -0x3002")):
                why = "other bit"
        if op.startswith("addiu ") and "$zero" in op:
            why = "init high" if int(op.split()[-1], 0) & 2 else "constant low"
        if row.get("observed") == "boot":
            why = "boot"
        if why == "restore" and not row.get("observed"):
            refs = [int(x, 16) for x in row["direct_refs"].split()]
            if refs and all(
                "move $a0, $zero" in (z.get(x - 4), z.get(x - 8)) for x in refs
            ):
                why = "clear arm, direct callers pass zero"
        data.append(
            [
                n,
                f"{k:X}",
                why,
                row.get("nearby_target", ""),
                row.get("direct_refs", ""),
                row.get("observed", ""),
                ipc(0),
                ipc(15),
                ipc(19),
                ipc(31),
                ipc(32),
            ]
        )
    return data


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    with ProcessPoolExecutor(6) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "build store role target direct_refs observed timer int3 int4 uart1 uart2".split()
        )
        for a in pool.map(audit, jobs(Path(sys.argv[1]))):
            w.writerows(a)
            f.flush()
