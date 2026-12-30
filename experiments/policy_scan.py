"""Survey stock SET pages in isolated emulator branches. No external I/O."""

import csv
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from checkpoint import Checkpoint
from core_matrix import jobs
from rx28 import configured


def probe(j, *, bank_b=None):
    i, name = j[:2]
    r = configured(j, True)
    m = r.m
    if bank_b is None:
        bank_b = "--bank-b" in sys.argv
    if bank_b and not name.endswith("pk1"):
        m.ee[44] = 1
    r.advance(2100)

    def key(k):
        r.press(k, hold=75)
        r.advance(r.time + 190)

    def focus():
        return " ".join(
            "".join(
                chr(v + 32) for v, l in zip(m.lcd[3200:3440], m.lcd) if l == 5
            ).split()
        )

    def save():
        for _ in range(14):
            if "SAVE" in focus():
                key(17)
                return bytes(m.ee)
            key(16)
        raise ValueError((i, focus(), m.screen()))

    if bank_b and name.endswith("pk1"):
        key(1)
    key(17)
    rows = []
    for _ in range(16):
        page = focus()
        if page == "EXIT":
            break
        if page in ("CONFIG", "TUN ANT", "RX ANT", "FAN NOISE", "TEMP/FANS"):
            home = Checkpoint(r)
            key(17)
            screen = " ".join(" ".join(m.screen()[:6]).split())
            cp = Checkpoint(r)
            try:
                control = save()
                cp.restore()
                actions = []
                if page == "CONFIG":
                    for d in range(7):
                        if any(k in focus() for k in ("REMOTE", "SO2R", "COMBINER")):
                            actions.append((focus(), [16] * d + [17]))
                        if "SAVE" in focus():
                            break
                        key(16)
                elif page in ("RX ANT", "TUN ANT"):
                    actions = [(focus(), [17])]
                elif page == "FAN NOISE":
                    actions = [("quiet", [15, 17])]
                else:
                    actions = [("fans", [16, 17])]
                for label, keys in actions:
                    cp.restore()
                    for k in keys:
                        key(k)
                    after = save()
                    diff = " ".join(
                        f"{k:x}:{a:02x}>{b:02x}"
                        for k, (a, b) in enumerate(zip(control[:0x8130], after))
                        if a != b
                    )
                    rows.append([i, name, page, label, diff, screen])
                if not actions:
                    rows.append([i, name, page, "none", "", screen])
            except Exception as ex:
                rows.append([i, name, page, "error", str(ex)[:120], screen])
            home.restore()
        key(16)
    return rows


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    with ProcessPoolExecutor(7) as pool, Path(sys.argv[2]).open("x", newline="") as out:
        w = csv.writer(out, lineterminator="\n")
        w.writerow(["id", "file", "page", "control", "delta", "screen"])
        start = (
            int(sys.argv[sys.argv.index("--start") + 1]) if "--start" in sys.argv else 0
        )
        for rows in pool.map(
            probe, (j for j in jobs(Path(sys.argv[1])) if j[0] >= start)
        ):
            w.writerows(rows)
            out.flush()
