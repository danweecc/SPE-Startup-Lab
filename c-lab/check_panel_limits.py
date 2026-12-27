"""Adverse LCD timings and captures of the controller's visible RAM."""

import os
import sys
from tempfile import TemporaryDirectory
from pathlib import Path
from check_tiles import new_workspace, Unified, pulse, traffic, feed, check


def run(folder, fault):
    with TemporaryDirectory() as td:
        path = Path(td) / "station"
        new_workspace(path, 7)
        r = Unified(path, True)
        r.features_on(1)
        r.frequency(14100)
        b = r.m.panel_bus

        def capture(label):
            if folder:
                from PIL import Image

                Image.frombytes(
                    "1", (240, 64), bytes(v ^ 255 for v in r.lcd_bitmap())
                ).resize((960, 256), Image.Resampling.NEAREST).save(
                    folder / (label + ".png")
                )

        r.advance(350)
        assert r.get(253) and r.lcd_bitmap() == r.display_bitmap()
        if not fault:
            capture("standby")
            r.lcd_dark(True)
            r.advance(350)
            assert r.get(254) == 2 and r.lcd_bitmap() == r.display_bitmap()
            capture("dark")
            pulse(r, 3)
            r.advance(3)
            assert r.get(254) == 3
            capture("warning")
            r.advance(350)
            assert (
                r.lcd_bitmap() == r.display_bitmap() and b.d.busy > 0 and not b.d.early
            )
            capture("fault")
        else:
            traffic(r)
            if fault == "PMP":
                b.hold = True
            else:
                b.d.stuck = True
            r.lcd_dark(True)
            for j in range(400):
                feed(r, j)
                r.step()
            r.advance(60)
            check(r.m.tx[1], 10)
            assert r.info()["panel_timeout"] and (r.get(35), r.get(36)) == (14060, 7140)
            n = b.visits
            pulse(r, 3)
            r.advance(5)
            assert r.mode == "FAULT" and not r.info()["PA"] and n == b.visits
        assert not b.visible_writes and not any(r.info()["watchdog"])
        print(fault or "slow", b.d.osc, b.d.busy, "PASS")


if __name__ == "__main__":
    os.environ["SPE_LCD_HZ"] = "400000"
    for f in ("", "PMP", "LCD"):
        run(Path(sys.argv[1]) if len(sys.argv) > 1 else None, f)
