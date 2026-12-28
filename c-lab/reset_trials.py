"""Observe continued execution of the other processor while one reboots."""

import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from peer_trials import Unified, VirtualPA, catalog, new_workspace
from single_reset import restart


def trial(args):
    i, cpu, case = args
    name = catalog()[i]["name"]
    with TemporaryDirectory() as td:
        path = Path(td) / "lab"
        new_workspace(path, i)
        r = Unified(path, strict=True)
        r.frequency(7140)
        r.advance(150)
        r.pa = VirtualPA(name, 8, 0.5, 25, supervised=True)
        r.pa.bridge = True
        r.peer_board()
        r.advance(60)
        r.panel_press(13)
        r.advance(390)
        r.dual_ptt(1, 1, 2)
        r.advance(80)
        assert r.mode == "TX" and r.pa.output["watts"], (name, r.mode)
        if case == "move":
            from rf_guard import Exciter

            r.suppression = Exciter()
            r.frequency(14050)
            for _ in range(250):
                r.step()
                if r.contacts.pending:
                    break
            assert r.contacts.pending, (name, r.mode)
        before = bytes(r.m.ee)
        alive = r.p if cpu == 1 else r.m
        prior = alive.report()["ms"]
        expired = dropped = last_power = None
        cut = None
        if case.startswith("spi"):
            from single_reset import InterruptedWord
            cut = InterruptedWord(r.m if cpu == 1 else r.p, int(case[3:]))
            for _ in range(50):
                r.step()
                if cut.prefix is not None:
                    break
            cut.end()
            assert cut.delivered == int(cut.edges == 32)

        if case == "watchdog":
            victim = r.m if cpu == 1 else r.p
            victim.dispatch.stalled = True
            for j in range(40):
                r.step()
                if r.pa.output["watts"]:
                    last_power = (j + 1) / 2
                if victim.dispatch.watchdog:
                    expired = (j + 1) / 2
                    break
            assert expired is not None
            dropped = len(alive.spi) + len(victim.spi)
            alive.spi.clear()
            victim.spi.clear()
        queued = len(alive.spi)
        restart(r, cpu)
        target = r.m if cpu == 1 else r.p
        # Hold just the newly reset core at its initialized entry for 25 ms.
        floating = case in ("pull_low", "pull_high")
        paused = floating or case == "gap"
        if paused:
            # Bracket an unknown external pull during a 25 ms boot gap.
            # Only model RF1 (CPU1) or the two radio inhibits (CPU2).
            if floating:
                bank, bits = (5, 2) if cpu == 1 else (1, 0xc000)
                original = target.lines.get(bank, 0)
                target.lines[bank] = (original & ~bits) | (bits if case == "pull_high" else 0)
            step = target.step
            target.step = lambda delta: None
        first = mask = None
        high = gap_peak = after_peak = 0
        for k in range(300):
            if paused and k == 50:
                if floating:
                    target.lines[bank] = original
                target.spi.clear()
                target.step = step
            r.step()
            if k < 50:
                gap_peak = max(gap_peak, r.pa.output["watts"])
            else:
                after_peak = max(after_peak, r.pa.output["watts"])
            if not r.pa.output["watts"] and first is None:
                first = (k + 1) / 2
            if r.p.lines[1] >> 14 & 3 == 3 and mask is None:
                mask = (k + 1) / 2
            if first is not None:
                high = max(high, r.pa.output["watts"])
            assert not r.p.report()["permit"] and not r.m.report()["permit"]
        after = r.mode
        r.dual_ptt(0, 1, 2)
        r.advance(100)
        assert bytes(r.m.ee) == before and alive.report()["ms"] > prior
        if cut:
            return [name, cpu, cut.edges, cut.delivered, cut.blocked, first, mask, high, after, r.mode]
        return [
            name,
            *([expired, dropped, last_power, gap_peak, after_peak] if floating or case == "watchdog" else []),
            cpu,
            case,
            queued,
            first,
            mask,
            high,
            after,
            r.mode,
            r.m.report()["fault"],
            r.p.report()["fault"],
        ]


if __name__ == "__main__":
    with ProcessPoolExecutor(6) as pool, open(sys.argv[1], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "build cpu edges delivered blocked zero_ms inhibit_ms resumed held released".split()
            if "--spi" in sys.argv else ["build"]
            + ("expiry_ms dropped last_power_ms gap_peak_W later_peak_W".split()
               if "--pulls" in sys.argv or "--watchdog" in sys.argv else [])
            + "cpu case queued first_zero_ms both_masked_ms resumed_peak held released fault1 fault2".split()
        )
        for row in pool.map(
            trial,
            [
                (i, c, v)
                for i in range(len(catalog()))
                for c in [1, 2]
                for v in (
                    ("spi1", "spi16", "spi31", "spi32") if "--spi" in sys.argv
                    else ("pull_low", "pull_high") if "--pulls" in sys.argv
                    else ("watchdog",) if "--watchdog" in sys.argv
                    else ("tx", "gap", "move")
                )
            ],
        ):
            w.writerow(row)
            f.flush()
