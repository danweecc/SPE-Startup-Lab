"""Matched original-firmware trials. No external serial or hardware interfaces."""

from pair_diff import (
    events,
    configured,
    jobs,
    response,
    new_workspace,
    transaction,
    TemporaryDirectory,
    Path,
)
from concurrent.futures import ProcessPoolExecutor
import csv, sys, json
from types import SimpleNamespace


def rig(job):
    with TemporaryDirectory() as td:
        p = Path(td) / "seed.db"
        new_workspace(p, job[0])
        img = bytearray(transaction(p)[2])
    for s in range(40, 96):
        at = 0x10400 + s * 3
        img[at : at + 3] = bytes([s, 100 + s, 0])
    r = configured(job, True, True)
    r.m.ee[:] = img
    return r


def key(r, k):
    r.send(bytes([85, 85, 85, 1, k, k]))


def cat(r, f):
    r.send(response("ICOM", f), 1, True)


def lines(r):
    m, p = r.m, r.p
    return (
        m.lines.get(5, 0) >> 1 & 1,
        p.lines.get(5, 0) & 1,
        m.lines.get(0, 0) >> 7 & 1,
        m.lines.get(6, 0) >> 14 & 1,
        m.i2c.word(33) >> 7 & 1,
        m.i2c.word(32),
        m.i2c.word(33) & ~128,
        m.i2c.word(34),
    )


def release(job, offset, extra=0):
    i, name, *_ = job
    r = rig(job)
    r.advance(2200)
    old = r.time
    previous = None
    data = []
    reads = []
    delay = offset if type(offset) == int else None
    for label, v, duration in events:
        if label == "level":
            break
        if label == "release":
            zero = r.time
        if type(v) == bool:
            r.setptt(int(v))
        elif type(v) == int and v > 100:
            freq = v
            if not (label == "keyed7100" and (offset == "post" or delay is not None)):
                cat(r, v)
        elif label != "operate":
            key(r, v)
        if label == "release":
            duration = 850
        if label == "ptt":
            duration += extra
        if label == "keyed7100" and offset == "long":
            duration = 900
        if label == "keyed7100":
            freq = 7100
        if label == "ptt":
            ptt = r.time
        t = r.time
        for k in range(2 * duration):
            if label == "release":
                if (offset == "post" and k == 20) or (
                    delay is not None and k == delay * 2
                ):
                    cat(r, 7100)
                if offset == "repeat" and k in (400, 800):
                    cat(r, 7100)
            elif (
                k
                and k % 400 == 0
                and not (
                    label == "keyed7100" and (offset == "post" or delay is not None)
                )
            ):
                cat(r, freq)
            if k == 2 * (duration - 110) and label != "release":
                key(r, 144)
            n = len(r.p.rx[1])
            r.step()
            if n != len(r.p.rx[1]):
                reads.append(r.time)
            cur = lines(r)
            if cur != previous:
                data.append((r.time, label, *cur))
                previous = cur
    changes = [[t - zero, label, *vals] for t, label, *vals in data if t >= ptt - 100]
    spi = []
    prev = {}
    for _, t, a, b, *_ in r.trace:
        if t < ptt - 100:
            continue
        for tag, val in [(35, a), (16, b), (5, b)]:
            if val >> 26 != tag:
                continue
            value = val & ({35: 0x7F, 16: 3, 5: 0xFFFFFF}[tag])
            if prev.get(tag) != value:
                prev[tag] = value
                spi.append([t - zero, tag, value])

    def edges(idx):
        return [
            (b[0], b[idx + 2])
            for a, b in zip(data, data[1:])
            if b[0] >= ptt and a[idx + 2] != b[idx + 2]
        ]

    def after(idx, val):
        return next((t - zero for t, x in edges(idx) if t >= zero and x == val), None)

    times = sorted(
        {t - zero for idx in range(5, 8) for t, x in edges(idx) if t >= zero}
    )
    if delay is not None:
        return [
            i,
            name,
            delay,
            next((t - zero for t in reads if t > zero), None),
            ";".join(
                str(t - zero)
                for _, t, a, b, *_ in r.trace
                if t >= zero and b >> 26 == 5
            ),
            next((t for t, k, v in spi if k == 5 and v == 7100), None),
            times[-1] if times else None,
        ]
    return dict(
        id=i,
        name=name,
        trial=offset,
        ptt=ptt - zero,
        k_on=next((t - ptt for t, x in edges(4) if x), None),
        k_off=after(4, 0),
        rf1_high=after(0, 1),
        rf0_high=after(1, 1),
        first=times[0] if times else None,
        last=times[-1] if times else None,
        slot=r.m.i2c.word(33) & 127,
        changes=changes,
        spi=spi,
    )


def test(args):
    job, kind = args
    return release(job, kind)


if __name__ == "__main__":
    root, out, workers, *cases = sys.argv[1:]
    targets = list(jobs(Path(root)))
    with (
        ProcessPoolExecutor(int(workers)) as pool,
        open(out + ".jsonl", "w") as log,
        open(out + ".csv", "w", newline="") as f,
    ):
        w = None
        for row in pool.map(test, [(j, k) for k in cases for j in targets]):
            print(json.dumps(row), file=log, flush=True)
            del row["changes"], row["spi"]
            if not w:
                w = csv.DictWriter(f, fieldnames=list(row))
                w.writeheader()
            w.writerow(row)
            f.flush()
