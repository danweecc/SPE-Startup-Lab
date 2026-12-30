"""Simulated AUTO pickup, drive protection, ALC and reset comparisons."""

import csv
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import sys
from types import SimpleNamespace
from web_pickup_trials import operating, catalog
from comparators import Comparators
from web_rf import FrontEnd
from reset_hold import ResetHold
from transfer_retention import Transfer
from coil_driver import Winding
from relay_qualification import assess


def analog(family, code, watts, shared, cable):
    # Isolate the analog network from CPU1's reaction to an overload.
    f = FrontEnd(family)
    f.configure(cable, 0)
    comp = Comparators()
    chip = SimpleNamespace(lines={6: 2}, pots=[code], adc=[0] * 9)
    first = direct = None
    for i in range(200):
        f.sample(0.5, watts, 1, chip, True, pickup_ok=not shared)
        chip.adc[4] = 0
        f.protect(0.5, True, comp, pickup_ok=not shared)
        if first is None and f.pin:
            first = (i + 1) * 0.5
        if direct is None and comp.inhibit:
            direct = (i + 1) * 0.5
    if shared or watts <= 5:
        assert first is None and direct is None
    if not shared and watts == 100 and not cable:
        assert first and direct
    return [
        watts,
        int(shared),
        int(cable),
        code,
        comp.watts_limit,
        direct,
        first,
        round(f.radio.volts, 5),
        round(f.actual, 5),
    ]


def run(name):
    lab, send, r = operating(name)
    rows = []
    for case in ("healthy", "downstream", "shared", "late", "overdrive"):
        shared = case == "shared"
        intact = case not in ("downstream", "overdrive")
        send("pickup", an4=intact, counter=intact, shared_loss=shared, ignore=True)
        watts = 100 if case == "overdrive" else 5
        send(
            "signal",
            port=1,
            ant=1,
            watts=watts,
            khz=7140,
            r=50,
            x=0,
            sequence=True,
            enabled=True,
            ptt=True,
            alc=case != "overdrive",
        )
        started = trip = direct = warning = None
        peak = 0
        for _ in range(440):
            lab.advance(0.5)
            if not r.pickup.actual:
                continue
            if started is None:
                started = r.time
            elapsed = r.time - started
            if direct is None and r.board.comparators.inhibit:
                direct = elapsed
            if trip is None and not r.m.port[0] & 0x4000:
                trip = elapsed
            if warning is None and r.g.get(928) & 16:
                warning = elapsed
            peak = max(peak, r.m.adc[2])
        assert started is not None, (case, name)
        if case == "healthy":
            code = r.m.pots[0]
        before = r.pickup.actual
        if case == "late":
            send("pickup", shared_loss=True)
        send("release")
        lab.advance(180)
        p = send("poll")["pickup"]
        row = [
            name,
            case,
            watts,
            peak,
            direct,
            trip,
            warning,
            before,
            p["watts"],
            p["adc"],
            p["counter"],
            p["mask"],
            p["contacts"],
            p["command"],
            p["seen"],
        ]
        rows.append(row)
        if case != "overdrive":
            assert trip is None and direct is None and before == 5 and peak > 0, row
            assert (warning is not None) == (case in ("shared", "downstream")), row
        else:
            assert direct is not None and trip is not None, row
        assert (
            p["watts"] == watts
            and p["mask"] == 3
            and p["contacts"] == 3
            and p["command"] is None
        ), row
        send("stopRF")
        lab.advance(350)
    return rows, [
        [name] + analog(r.g.family, code, w, s, c)
        for w in (0.25, 5, 50, 85, 86, 100)
        for s in (False, True)
        for c in (False, True)
    ]


def reset(name, mute, kind):
    # Replay prior reset timing. Hold electronics keep power for the entire test.
    hold = ResetHold()
    relay = Transfer("low", winding=Winding())

    def watts(t):
        if kind == "return" and 20 <= t < 25:
            return 0
        if kind == "quiet" and t >= 20:
            return 0
        return 5

    for n in range(801):
        t = n / 10
        if kind == "comparator":
            quiet = watts(t) < 85
        elif kind == "unknown":
            quiet = None
        else:
            quiet = watts(t) < 0.001
        held = hold.sample(
            t, ptt=t < 10, quiet=quiet and t >= mute if quiet is not None else None
        )
        relay.sample(t, "H" if held else "L", 1)
    edge = relay.first(2)
    assert (edge is None) == (kind in ("independent", "unknown"))
    return [
        name,
        kind,
        mute,
        hold.released,
        None if edge is None else round(edge, 3),
        None if edge is None else watts(edge),
    ]


def isolation(out):
    # One topology, no claim of independently verified smaller-board wiring.
    from itertools import product

    with (out / "routes.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        groups = ("selector", "KIN", "KOUT", "filter", "ant")
        w.writerow(["KIN", "KOUT", *groups[:1], "K3", "K15", *groups[3:]])
        for a, b in product((0, 1, "moving"), repeat=2):
            moving = tuple(k for k, v in (("KIN", a), ("KOUT", b)) if v == "moving")
            paths = [assess(g, a == 1, b == 1, moving=moving)[0] for g in groups]
            assert paths[0] == {"radio1", "radio2", "aux"} and paths[1] == {"selected"}
            assert paths[2] and (bool(paths[-1]) == (a == b or bool(moving)))
            w.writerow([a, b, *["+".join(sorted(x)) for x in paths]])


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    out = Path(sys.argv[1])
    out.mkdir(exist_ok=True, parents=True)
    isolation(out)
    names = [r["name"] for r in catalog()]
    src = Path(__file__).resolve().parents[1] / "hardware/transfer-guard/retention.csv"
    with src.open() as f:
        times = {row["build"]: float(row["inhibit_ms"]) for row in csv.DictReader(f)}
    with (out / "hold.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow("profile case inhibit_ms latch_release_ms K3_ms drive_W".split())
        for name in names:
            for kind in ("comparator", "independent", "unknown", "quiet", "return"):
                w.writerow(reset(name, times[name], kind))
    with (out / "protection.csv").open("w", newline="") as a, (out / "analog.csv").open(
        "w", newline=""
    ) as b, ProcessPoolExecutor(5) as pool:
        x, y = [csv.writer(f, lineterminator="\n") for f in (a, b)]
        x.writerow(
            "profile case request_W peak_AN2 direct_ms RA14_ms mismatch_ms keyed_W tail_W AN4 counter_kHz inhibit contacts command_ms seen".split()
        )
        y.writerow(
            "profile request_W shared_loss ALC P0 reference_W direct_ms RA14_ms ALC_V actual_W".split()
        )
        for results, sweep in pool.map(run, names):
            x.writerows(results)
            y.writerows(sweep)
            a.flush()
            b.flush()
