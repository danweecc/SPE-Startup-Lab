"""Reproducible offline traffic and RF fixtures for both replacement processors."""

import csv, sys, random
from concurrent.futures import ProcessPoolExecutor
from tempfile import TemporaryDirectory
from pathlib import Path
from phase_replay import symbols, Unified, new_workspace, VirtualPA, catalog, uart
from settings import SIM


def frame(cmd):
    return bytes([85] * 3 + [1, cmd, cmd])


def queue(m, ch):
    base = (symbols(1 + m.peer)["outgoing"] & 65535) + ch * (144 if m.peer else 2064)
    return tuple(m.c.get(base + j) for j in (0, 4, 8, 12))


def traffic(r):
    r.m.dispatch.baud[1] = 115200
    r.p.dispatch.baud = [19200, 19200]
    if r.strict:
        from settings import layout
        offset = int(not (layout(r.snapshot[0]) & 255))
    else:
        offset = r.p.c.get(SIM + 48 * 4)
    kind = (offset + 1) << 8
    for k in (39, 40):
        r.put(k, 0x30000 | kind)
    r.advance(10)
    for m in (r.m, r.p):
        for t in m.tx:
            t.clear()


def feed(r, j):
    if j % 40 == 0:
        r.m.dispatch.incoming[1].extend(frame(144 if j % 80 else 128))
    if j % 20 == 0:
        for port, f in enumerate([7140, 14060]):
            r.p.dispatch.incoming[port].extend(f"FA{f * 1000:011d};".encode())


def check(data, count):
    pos = 0
    for j in range(count):
        size = 76 if j % 2 else 371
        pkt = data[pos : pos + size]
        assert len(pkt) == size and pkt[:3] == b"\xaa" * 3, (j, len(pkt))
        if j % 2:
            assert (
                pkt[3] == 67
                and sum(pkt[4:71]) == int.from_bytes(pkt[71:73], "little")
                and pkt[-3:] == b",\r\n"
            )
        else:
            assert pkt[3] == 106 and 1 + sum(pkt[8:-2]) == int.from_bytes(
                pkt[-2:], "little"
            )
        pos += size
    assert pos == len(data)


def trial(args):
    i, case, ms = args
    rng = random.Random(8300 + i)
    with TemporaryDirectory() as td:
        p = Path(td) / "temp"
        new_workspace(p, i)
        r = Unified(p, True)
        r.frequency(14060)
        r.advance(150)
        name = catalog()[i]["name"]
        rebound = case == "rebound"
        if rebound:
            case = "quiet"
        if case == "quiet":
            r.load = 50 + 0j
            r.pa = VirtualPA(name, 8, 0.5, 25)
            r.pa.bridge = True
            r.advance(400)
            uart(r, 13)
            r.p.port[5] = 0
            r.advance(750)
            assert r.mode == "TX" and r.pa.output["watts"] > 0
            r.quiet_switch = True
        traffic(r)
        if case == "quiet":
            r.rf_monitor.events.clear()
            r.frequency(7140)
        if case == "tune":
            r.put(111, 9)
        pulses = 0
        first = None
        modes = set()
        for j in range(2 * ms):
            feed(r, j)
            if case == "stream":
                if j % 1000 == 0:
                    r.put(41, (j // 1000) & 1)
                if rng.randrange(97) == 0:
                    r.forced = rng.choice((1, 2))
                    r.apply_pins()
                    r.forced = 0
                    r.apply_pins()
                    pulses += 1
            if case == "quiet":
                if j == 80:
                    r.pa.drive = 0
                if j == 86:
                    r.pa.drive = 8
                if j == 100:
                    r.pa.drive = 0
                if j == 360 or (rebound and first):
                    r.pa.drive = 8
            if case == "tune" and j == 100:
                r.forced = 2
                r.apply_pins()
                r.forced = 0
                r.apply_pins()
                pulses += 1
            r.step()
            modes.add(r.mode)
            if case == "quiet" and r.rf_monitor.events and first is None:
                first = (j + 1) / 2
            if j >= 40 and case != "tune" and not rebound:
                assert (r.get(35), r.get(36)) == (14060, 7140), (
                    i,
                    r.get(35),
                    r.get(36),
                )
        r.advance(45)
        check(r.m.tx[1], ms // 20)
        info = r.info()
        queues = [queue(r.m, 1), queue(r.p, 0), queue(r.p, 1)]
        assert all(h == t and drops == 0 for h, t, drops, peak in queues)
        assert not any(info["watchdog"]) and not info["PA"] and not r.snapshot[1]
        if rebound:
            assert (
                first and info["overlap_count"] and r.mode == "FAULT" and r.get(96) == 0
            )
            case = "rebound"
        else:
            assert not info["overlap_count"]
        assert sum(r.protection_history()["interrupts"]) == pulses
        if case == "stream":
            assert (
                all(q and q == b"IF;" * (len(q) // 3) for q in r.p.tx)
                and not info["fault"]
            ), (i, r.p.tx, r.mode)
        if case == "quiet":
            assert (
                first
                and first >= 55
                and r.mode == "HOLD"
                and r.m.state == "READY"
                and not r.get(96)
            )
            assert all(
                e["peak_w"] <= r.rf_monitor.threshold for e in r.rf_monitor.events
            )
        if case == "tune":
            assert "TUNING" in modes and r.mode == "FAULT"
        return dict(
            id=i,
            build=name,
            case=case,
            ms=ms,
            frames=ms // 20,
            bytes=len(r.m.tx[1]),
            cat1=len(r.p.tx[1]),
            cat2=len(r.p.tx[0]),
            peak=queues[0][3],
            edges=pulses,
            first_ms=first,
            overlap=info["overlap_count"],
            state=r.mode,
        )


if __name__ == "__main__":
    jobs = [(7, "rebound", 240), (7, "stream", 10000), (7, "tune", 1000)] + [
        (i, "quiet", 240) for i in range(37)
    ]
    with ProcessPoolExecutor(4) as pool, open(sys.argv[1], "w", newline="") as f:
        for j, row in enumerate(pool.map(trial, jobs)):
            if not j:
                writer = csv.DictWriter(f, fieldnames=list(row))
                writer.writeheader()
            writer.writerow(row)
            f.flush()
