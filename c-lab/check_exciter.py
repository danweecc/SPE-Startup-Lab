"""Replacement simulator only. Test preferences, LCD, virtual radio, PA and rollback."""

from unified import Unified, new_workspace, transaction, catalog, Path
from tempfile import TemporaryDirectory
from virtual_pa import VirtualPA
from stock_copy import stock_copy
from concurrent.futures import ProcessPoolExecutor
from dashboard import request
from types import SimpleNamespace
import sys, csv, preferences


def trial(i):
    with TemporaryDirectory() as td:
        p = Path(td) / "station"
        name = catalog()[i]["name"]
        new_workspace(p, i)
        req = dict(radio="FLEX-RADIO", baud=9600)
        base = transaction(p)[2]
        transaction(p, dict(cat1=req, cat2=req))
        before = transaction(p)[2]
        r = Unified(p, True)
        r.frequency(14050)
        r.advance(200)
        prefs = dict(
            r.prefs,
            dark=True,
            pc=True,
            alc=True,
            tune_ms=5000,
            levels={"12": 16, "13": 27, "14": 38},
        )
        server = SimpleNamespace(write=True)
        if i == 25:
            del prefs["levels"]["14"]
        request(r, server, dict(action="prefs", prefs=prefs))
        r = Unified(p, True)
        r.features_on(1)
        r.frequency(14050)
        assert r.prefs == prefs and r.dark and r.get(168) == 5000
        r.advance(180)
        request(r, server, dict(action="radio_fixture", on=True))
        request(r, server, dict(action="explore"))
        for page in range(1, 5):
            r.advance(100)
            assert r.get(156) == page, (i, page, r.get(156))
            dark = r.display_bitmap()
            r.lcd_dark(False)
            r.advance(100)
            light = r.display_bitmap()
            assert all(a ^ b == 255 for a, b in zip(dark, light)), (i, page)
            if i == 7:
                from PIL import Image

                for label, data in [("light", light), ("dark", dark)]:
                    Image.frombytes(
                        "1", (240, 64), bytes(x ^ 255 for x in data)
                    ).resize((960, 256), Image.Resampling.NEAREST).save(
                        Path(sys.argv[1]) / f"{page}-{label}.png"
                    )
            r.lcd_dark(True)
            request(r, server, dict(action="key", key=17))
            assert r.get(159) == 1
            request(r, server, dict(action="key", key=16 if page < 4 else 12))
        assert not r.get(156)

        def toggle():
            r.put(111, 13)
            r.advance(95)

        toggle()
        power = r.radio_power[0]
        assert power == (16, 27, 38)[r.get(118)], (i, power, r.mode)
        toggle()
        assert r.radio_power == [75, 75]
        r.advance(350)
        toggle()
        r.pa = VirtualPA(name, 50, 0.5, 25)
        r.pa.bridge = True
        r.load = 50 + 0j
        r.p.port[5] = 0
        r.advance(1100)
        state = r.pa.output
        assert (
            state["bias"]
            and state["reduction"] > 0
            and r.get(151) == state["an4"]
            and not r.info()["PA"]
        ), (i, r.mode, state)
        r.pa.drive = 95
        r.advance(15)
        assert not r.pa.output["bias"] and r.info()["trip"] & 1 and not r.info()["PA"]
        assert transaction(p)[2] == before
        for compatible in [False, True]:
            dst = Path(td) / str(compatible)
            stock_copy(p, dst, compatible)
            assert preferences.read(dst, i) == preferences.DEFAULT
            if not compatible:
                assert transaction(dst)[2] == base
        return [
            i,
            name,
            power,
            *[state[k] for k in ("watts", "effective_drive", "an4")],
            "PASS",
        ]


if __name__ == "__main__":
    with (
        ProcessPoolExecutor(5) as pool,
        open(Path(sys.argv[1]) / "integrated.csv", "w", newline="") as f,
    ):
        w = csv.writer(f)
        w.writerow("id build power output_W effective_W an4 result".split())
        for row in pool.map(trial, range(37)):
            w.writerow(row)
            f.flush()
