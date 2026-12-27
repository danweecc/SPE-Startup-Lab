"""Direct SPI and UART fixtures for original and replacement receiver comparisons."""

import csv
import os
import sys
from collections import deque
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from types import SimpleNamespace

from radio_frames import frame
from settings import catalog, SIM, Core, choices, layout, readback
from settings_lab import IO, configured, jobs


class Receiver:
    def __init__(self, job, stock, row, side=0):
        self.stock = stock
        i = job[0]
        self.side = side
        self.ch = 1 - side
        self.p = p = configured(job).p if stock else Core(readback("2watch"), 1, 0)
        if not stock:
            p.partner = SimpleNamespace(spi=deque())
            p.c.put(SIM + 200, i)
            p.c.put(SIM + 192, int(not (layout(i) & 255)))
            p.c.put(SIM + 204, int((layout(i) >> 8 & 255) != 12))
        self.slot = self.t = self.khz = 0
        self.poll = []
        code = int(row["code"]) | int(row["bit7"] or 0) << 7
        arg = int(row["model_code"] or 255)
        word = (3 << 16) | (code << 8) | arg
        self.words = [(33 << 26) | word, (34 << 26) | word, 0x8C002202 | side]

    def advance(self, ms, data=b""):
        p = self.p
        if data:
            p.rx[self.ch].extend(data)
            if self.stock:
                p.flag(0x81040 if self.ch else 0x81030, 512 if self.ch else 1 << 27)
        for _ in range(2 * ms):
            self.t += 1
            p.step(18000)
            if p.tx[self.ch]:
                self.poll.append((self.t, bytes(p.tx[self.ch])))
                p.tx[self.ch].clear()
            if self.stock:
                if p.pending is None:
                    continue
                w = p.pending
                p.pending = None
                if not p.c.get(IO + 0x5A00) & 0x8000:
                    continue
                p.spi.clear()
                p.flag(0x81040, 128)
            else:
                w = p.partner.spi.popleft()
            if w >> 26 == 5 + self.side:
                self.khz = w & 0xFFFFFF
            p.spi.append(self.words[self.slot])
            self.slot = (self.slot + 1) % 3
        return self.khz


def band_survey(job):
    row = next(
        x for x in choices(job[0]) if x["model_code"] == "14" and x["bit7"] != "1"
    )
    out = []
    for side in range(2):
        r = Receiver(job, "--guest" not in sys.argv, row, side)
        r.advance(1300)
        for code in range(16):
            r.p.port[4] = code << (0 if side else 4)
            out.append([job[0], side + 1, code, r.advance(230)])
    return out


def survey(job):
    out = []
    for row in choices(job[0]):
        r = Receiver(job, "--guest" not in sys.argv, row)
        r.advance(1300)
        r.poll.clear()
        r.advance(1100)
        data = b"".join(x[1] for x in r.poll)
        freq = 14050
        wire = frame(row, freq)
        if wire:
            r.advance(350, wire)
        out.append(
            [
                job[0],
                row["radio"],
                row["model_code"],
                row["bit7"],
                data.hex(),
                r.khz,
                wire.hex(),
            ]
        )
    return out


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    with ProcessPoolExecutor(6) as pool, open(sys.argv[2], "w", newline="") as f:
        wr = csv.writer(f, lineterminator="\n")
        wr.writerow(
            ["id", "input", "code", "khz"]
            if "--bands" in sys.argv
            else ["id", "radio", "model_code", "bit7", "poll_hex", "khz", "fixture_hex"]
        )
        for rows in pool.map(
            band_survey if "--bands" in sys.argv else survey,
            [(i,) for i in range(len(catalog()))]
            if "--guest" in sys.argv
            else jobs(Path(sys.argv[1])),
        ):
            wr.writerows(rows)
            f.flush()
