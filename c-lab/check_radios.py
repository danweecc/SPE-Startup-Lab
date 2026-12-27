"""Replacement virtual CAT power profiles, drive coupling and restoration."""

from unified import Unified, Path, new_workspace, transaction
from virtual_pa import VirtualPA
from settings import choices
from tempfile import TemporaryDirectory
from concurrent.futures import ProcessPoolExecutor
import sys, csv


def test(args):
    i, mode = args
    name = ["", "FLEX-RADIO", "KENWOOD", "YAESU", "ICOM"][mode]
    rows = [
        x
        for x in choices(i)
        if x["radio"] == name
        and x["bit7"] != "1"
        and (mode != 3 or x["model_code"] == "13")
    ]
    if not rows or (mode == 4 and not int(rows[0]["civ_max"])):
        return [i, name, "unavailable"]
    req = dict(radio=name, baud=9600, option=rows[0]["option"], model=rows[0]["model"])
    if mode == 4:
        req["civ"] = 148
    with TemporaryDirectory() as td:
        p = Path(td) / "station"
        new_workspace(p, i)
        transaction(p, dict(cat1=req, cat2=req))
        r = Unified(p, True)
        r.frequency(14050)
        r.advance(175)
        r.save_preferences(
            dict(
                r.prefs,
                radios=[mode] * 2,
                pc=True,
                couple=True,
                levels={str(j): 32 for j in (12, 13, 48, 49)},
            )
        )
        r.loop_radio = True
        r.p.dispatch.baud = [9600] * 2
        r.radio_power = [173, 174] if mode == 4 else [73, 74]
        before = r.radio_power[:]
        r.pa = VirtualPA("sample.pk2", 50, 0.5, 25)
        for side in [0, 1]:
            if side:
                r.put(111, 1)
            r.advance(410)
            r.put(111, 13)
            r.advance(90)
            target = 82 if mode == 4 else 32
            assert r.radio_power[side] == target, (
                i,
                mode,
                side,
                r.mode,
                r.get(118),
                r.radio_power,
                hex(r.get(39 + side)),
                bytes(r.p.tx[1 - side])[-64:],
            )
            assert abs(r.pa.output["source_drive"] - 16) < 0.1
            r.put(111, 13)
            r.advance(105)
            assert r.radio_power == before and not r.info()["PA"]
        return [i, name, "PASS", target, *before]


if __name__ == "__main__":
    with ProcessPoolExecutor(5) as pool, open(sys.argv[1], "w", newline="") as f:
        w = csv.writer(f)
        w.writerow("id radio result target restore1 restore2".split())
        for row in pool.map(test, [(i, m) for i in range(37) for m in range(1, 5)]):
            w.writerow(row)
            f.flush()
