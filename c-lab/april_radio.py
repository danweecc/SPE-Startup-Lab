"""Exercise Icom input handling on the two private April builds."""

import csv
import os
import sys
from pathlib import Path

from radio_matrix import Receiver, choices, frame, jobs


def run(j, side, arg):
    row = next(x for x in choices(j[0]) if x["radio"] == "ICOM")
    r = Receiver(j, sys.argv[1] != "-", row, side)
    r.words[side] = (r.words[side] & ~255) | arg
    r.advance(1300)
    r.poll.clear()
    r.advance(1050)
    out = [j[1], side + 1, hex(arg), b"".join(x[1] for x in r.poll).hex()]
    for val, src, dst, cmd in [
        (14050, 164, 0, 0),
        (7100, 148, 0, 0),
        (21200, 164, 224, 3),
        (18120, 148, 224, 3),
    ]:
        packet = bytearray(frame(row, val))
        packet[2:5] = bytes((dst, src, cmd))
        out.append(r.advance(350, packet))
    return out


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    w = csv.writer(sys.stdout, lineterminator="\n")
    w.writerow(
        [
            "file",
            "input",
            "arg",
            "poll_hex",
            "broadcast_A4",
            "broadcast_94",
            "reply_A4",
            "reply_94",
        ]
    )
    from settings import catalog

    for j in (
        [(i, catalog()[i]["name"]) for i in (29, 31)]
        if sys.argv[1] == "-"
        else jobs(Path(sys.argv[1]))
    ):
        if j[0] in (29, 31):
            for side in range(2):
                for arg in (255, 164, 148):
                    w.writerow(run(j, side, arg))
                    sys.stdout.flush()
