"""Exercise real compiled panel updates and compare each with a full redraw."""
import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from peer_trials import Unified, catalog, new_workspace


def trial(i):
    with TemporaryDirectory() as td:
        path = Path(td) / "station"
        new_workspace(path, i)
        r = Unified(path, True, strict=True)
        r.features_on(1)
        r.frequency(7140)
        r.advance(250)
        before = bytes(r.m.ee)
        rows = []

        def compare(label, change):
            r.advance(200)
            old = r.lcd_bitmap()
            frame = r.get(253)
            start = r.time
            change()
            for _ in range(560):
                r.step()
                if r.get(253) != frame:
                    break
            dt = r.time - start
            partial = r.lcd_bitmap()
            assert partial != old and partial == r.display_bitmap(), (i, label, r.mode, dt)
            r.lcd_dark(True)
            r.advance(250)
            assert r.lcd_bitmap() != partial
            r.lcd_dark(False)
            r.advance(250)
            assert r.lcd_bitmap() == partial == r.display_bitmap(), (i, label, r.mode)
            rows.append([catalog()[i]["name"], label, r.mode, dt])

        r.panel_press(6)
        assert r.get(116)
        compare("manual_C", lambda: r.panel_press(8))
        r.panel_press(12)
        r.advance(200)
        r.dual_ptt(1, 1, 2)
        r.advance(90)
        r.m.adc[2:5] = [70, 5, 8]
        compare("through_SWR", lambda: r.m.adc.__setitem__(3, 12))
        assert r.mode == "STANDBY_TX", r.mode
        r.m.adc[2:5] = [0, 0, 0]
        r.dual_ptt(0, 1, 2)
        r.advance(150)
        r.panel_press(13)
        r.advance(300)
        r.dual_ptt(1, 1, 2)
        r.advance(100)
        r.m.adc[2:5] = [120, 5, 8]
        compare("TX_power", lambda: r.m.adc.__setitem__(2, 160))
        assert r.mode == "TX", r.mode
        b = r.m.panel_bus
        assert not b.d.early and not b.visible_writes and not b.overrun
        assert not r.m.report()["permit"] and not r.p.report()["permit"]
        assert bytes(r.m.ee) == before and not r.m.dispatch.stats["over_budget"]
        return rows


if __name__ == "__main__":
    with ProcessPoolExecutor(5) as pool, open(sys.argv[1], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow("build change mode latency_ms".split())
        for rows in pool.map(trial, range(37)):
            w.writerows(rows)
            f.flush()
