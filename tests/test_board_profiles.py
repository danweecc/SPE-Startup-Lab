"""Replay measured directions and commands without proprietary packages."""

import csv
from pathlib import Path
from types import SimpleNamespace as NS

from board_profiles import MODELS, identify, profile
from expander import MCP, Bus
from flash import catalog
from motherboard import FilterBoard
from relay_bank import Contacts


def check():
    entries = {v["name"]: v for v in catalog()}
    n = 0
    with (
        Path(__file__)
        .resolve().parents[1].joinpath("hardware")
        .joinpath("board-events.csv")
        .open(encoding="utf8") as f
    ):
        for a in csv.DictReader(f):
            if not a["step"].startswith("band"):
                continue
            n += 1
            name = a["build"]
            m, p = entries[name]["images"]
            bus = Bus()
            r = NS(m=NS(spec=m, i2c=bus), p=NS(spec=p), package_name=name, time=0)
            cfg = profile(r)
            assert cfg["model"] == MODELS[name[-3:]]
            r.board = NS(profile=cfg)
            for dev in [33] if cfg["rails"] else [33, 34]:
                chip = bus.chips[dev] = MCP()
                chip.reg[:2] = [0, cfg["dir_b"] if dev == 33 else 0]
                w = int(a[f"out{dev:X}"], 16)
                chip.reg[20:22] = [w & 255, w >> 8]
            s = FilterBoard()
            s.update(r)
            r.time = 10
            s.update(r)
            if cfg["rails"]:
                assert s.valid and s.command == s.contacts and 1 <= s.command <= 7
                s.failure = s.command
                s.update(r)
                assert s.coil == 0
            else:
                band = a["lcd_bottom"].split("~")[1].strip().split("m")[0].strip()
                assert not s.valid and band in s.band.split("/")
                rack = Contacts()
                rack.update(0, bus, s)
                rack.advance(50)
                assert rack.bits("F", 16) == s.lines
                bus.chips[34].reg[1] = 255
                s.update(r)
                assert s.band is None
    assert n == 481
    assert identify("unknown", "unknown")[1] == "raw"
    h = [i["sha"] for i in entries["08_06_26_A_V3.pk2"]["images"]]
    assert " or " in identify(*h)[0]
    assert (
        identify(*h, "08_06_26_A_T.pk4")[1] == "direct"
        and " or " in identify(*h, "08_06_26_A_T.pk4")[0]
    )
    print(
        "PASS",
        n,
        "band observations, decoder fault, 16 output lines, direction guard and label ambiguity",
    )


if __name__ == "__main__":
    check()
