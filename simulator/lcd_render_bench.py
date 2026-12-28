"""Compare identical six-dot frames, including addressing and status reads."""

import csv, sys
from pathlib import Path
import os
from t6963 import LCD, SAP1024B

FONT = (Path(__file__).resolve().parents[1] / "evidence" / ("spe-font.bin")).read_bytes()


def spans(old, new):
    i = 0
    while i < len(new):
        if new[i] == old[i]:
            i += 1
            continue
        start = i
        while i < len(new) and new[i] != old[i]:
            i += 1
        yield start, new[start:i]


def transfer(addr, data, auto):
    yield False, addr & 255
    yield False, addr >> 8
    yield True, 0x24
    if auto:
        yield True, 0xB0
    for v in data:
        yield False, v
        if not auto:
            yield True, 0xC0
    if auto:
        yield True, 0xB2


class Sender:
    """One non-waiting poll attempt per call. Model posted PMP reads in pairs."""

    def __init__(self, lcd):
        self.d = lcd
        self.deadline = lcd.now + 1000000

    def service(self, cmd, v):
        d = self.d
        if d.now >= self.deadline:
            raise TimeoutError("LCD not responding")
        mask = 8 if d.auto else 3
        status = d.status()
        d.status()
        if status & mask != mask:
            return False
        if not d.write(cmd, v):
            raise AssertionError("early write")
        self.deadline = d.now + 1000000
        return True


def measure(d, blocks, auto):
    start = d.now
    polls = d.polls
    tx = d.accepted
    stores = d.stores
    sender = Sender(d)
    for addr, data in blocks:
        for cmd, v in transfer(addr, data, auto and len(data) > 2):
            # The benchmark drives successive service opportunities immediately.
            while not sender.service(cmd, v):
                pass
    d.now = max(d.now, d.ready)
    return dict(
        payload=d.stores - stores,
        tx=d.accepted - tx,
        status_reads=d.polls - polls,
        us=round((d.now - start) / 1000, 3),
    )


def pack(frame):
    if len(frame) != 1920:
        raise ValueError(len(frame))
    return bytes(
        (int.from_bytes(frame[i : i + 3], "big") >> shift) & 63
        for i in range(0, 1920, 3)
        for shift in (18, 12, 6, 0)
    )


def cells(frame):
    return [
        frame[y * 320 + x : y * 320 + x + 320 : 40] for y in range(8) for x in range(40)
    ]


def digits(value):
    frame = bytearray(2560)
    for j, ch in enumerate(str(value)):
        for y in range(24):
            line = FONT[(ord(ch) - 32) * 8 + y // 3]
            word = sum(3 << (2 * k) for k in range(6) if line >> k & 1)
            pos = (y + 16) * 40 + 6 + j * 2
            frame[pos : pos + 2] = bytes([word >> 6, word & 63])
    return bytes(frame)


def compare(frames, osc):
    # Preload only the distinct nonblank tiles needed by this workload.
    glyphs = {bytes(8): 0}
    maps = {}
    for name, f in frames:
        for g in cells(f):
            if g not in glyphs:
                glyphs[g] = 127 + len(glyphs)
        if len(glyphs) <= 129:
            maps[name] = bytes(glyphs[g] for g in cells(f))
    for strategy in (
        "bitmap-normal",
        "bitmap-auto",
        "bitmap-dirty",
        "tiles-dirty",
        "tiles-full",
    ):
        if os.environ.get("SPE_LCD_MODULE") == "LT-24064A1-603":
            d = SAP1024B(osc=osc)
            d.rd, d.wr = 556, 584
        else:
            d = LCD(osc)
        tiled = strategy.startswith("tiles")
        if tiled and len(glyphs) > 129:
            continue
        d.display = 0x94 if tiled else 0x98
        d.mode = 0x84 if tiled else 0x80
        if tiled:
            yield dict(
                strategy=strategy,
                event="preload",
                **measure(d, [(0x1C00, b"".join(list(glyphs)[1:]))], True),
            )
        old = bytes(320 if tiled else 2560)
        base = 3200 if tiled else 0
        for event, frame in frames:
            new = maps[event] if tiled else frame
            runs = spans(old, new) if strategy.endswith("dirty") else [(0, new)]
            row = measure(
                d, ((base + i, v) for i, v in runs), strategy != "bitmap-normal"
            )
            assert d.raster(FONT) == frame, (strategy, event)
            assert d.early == 0
            yield dict(strategy=strategy, event=event, **row)
            old = new


def guest(profile=7):
    from tempfile import TemporaryDirectory

    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "c-lab"))
    from unified import Unified, new_workspace

    with TemporaryDirectory() as folder:
        path = Path(folder) / "station"
        new_workspace(path, profile)
        r = Unified(path, True)
        r.features_on(1)
        for label, f in [("start", 14100), ("retune", 14102), ("band", 7100)]:
            r.frequency(f)
            r.advance(400)
            yield label, pack(r.display_bitmap())


def main(out):
    frames = list(guest())
    assert len(set(f for _, f in frames)) == 3
    with open(out, "w", newline="") as stream:
        w = csv.DictWriter(
            stream,
            fieldnames="osc workload strategy event payload tx status_reads us".split(),
        )
        w.writeheader()
        for osc in (2457600, 3000000, 5500000):
            for workload, seq in (
                (
                    "digits",
                    [
                        ("initial", digits(1250)),
                        ("one", digits(1251)),
                        ("four", digits(9876)),
                    ],
                ),
                ("cpu1", frames),
            ):
                for row in compare(seq, osc):
                    w.writerow(dict(osc=osc, workload=workload, **row))


def profile_bench(i):
    frames = list(guest(i))
    assert len(set(f for _, f in frames)) == 3
    return [dict(profile=i, **row) for row in compare(frames, 2457600)]


def fleet(out):
    from concurrent.futures import ProcessPoolExecutor

    with ProcessPoolExecutor(5) as pool, open(out, "w", newline="") as stream:
        w = csv.DictWriter(
            stream,
            fieldnames="profile strategy event payload tx status_reads us".split(),
        )
        w.writeheader()
        for rows in pool.map(profile_bench, range(37)):
            w.writerows(rows)
            stream.flush()


if __name__ == "__main__":
    main(sys.argv[1])
    if len(sys.argv) > 2:
        fleet(sys.argv[2])
