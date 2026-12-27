"""Verify volatile UART controls and standby metering on each layout."""

from pathlib import Path
from tempfile import TemporaryDirectory
from concurrent.futures import ProcessPoolExecutor
import json
from unified import Unified, new_workspace, transaction, catalog
from serial_config import Link, Local
from virtual_pa import VirtualPA


def check(i):
    with TemporaryDirectory() as d:
        p = Path(d) / "operating"
        new_workspace(p, i)
        r = Unified(p, True)
        r.features_on(3)
        r.frequency(14050)
        r.advance(180)
        link = Link(Local(r))
        for k, v in [
            ("frequency", 7100),
            ("power", 1),
            ("input", 2),
            ("input", 1),
            ("antenna", 2),
        ]:
            link.control(k, v)
            r.advance(150)
            assert r.mode == "STANDBY", (i, k, r.mode)
        assert r.get(108) == 7100 and r.m.report()["antenna"] == 2 and r.get(118) == 1
        r.pa = VirtualPA(catalog()[i]["name"], 25, 0.5, 25)
        r.p.port[5] = 0
        r.advance(100)
        m = r.pa.output
        assert (
            r.mode == "STANDBY_TX"
            and m["through_w"] == 25
            and not m["bias"]
            and not m["watts"]
            and m["swr_atu"]
            and m["swr_ant"]
        ), (i, r.mode, m)
        try:
            link.control("frequency", 14050)
        except ValueError as ex:
            assert "denied" in str(ex)
        else:
            raise AssertionError("accepted while keyed")
        r.p.port[5] = 4096
        r.advance(100)
        assert r.mode == "STANDBY" and not r.m.adc[2]
        assert transaction(p)[1] == 0
        return dict(
            profile=i,
            radio=m["through_w"],
            pa=m["watts"],
            bias=m["bias"],
            swr=m["swr_atu"],
        )


if __name__ == "__main__":
    with ProcessPoolExecutor(4) as pool:
        tasks = [pool.submit(check, i) for i in range(37)]
        for i, t in enumerate(tasks):
            try:
                print(json.dumps(t.result()), flush=True)
            except Exception as exc:
                print(i, repr(exc), flush=True)
        for t in tasks:
            t.result()
