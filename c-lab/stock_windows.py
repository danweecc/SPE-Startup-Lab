"""Extract only the stock RF counter window lengths and multiplier."""

import csv
import sys
from pathlib import Path

from core_matrix import jobs
from fw import dis
from meter import profile


def extract(root, out):
    with out.open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["build", "open_ticks", "reset_ticks", "multiplier"])
        for _, name, main, _ in jobs(root):
            gate = profile(main, dis(main))
            w.writerow([name, gate["low"], gate["high"], gate["mult"]])


if __name__ == "__main__":
    extract(Path(sys.argv[1]), Path(sys.argv[2]))
