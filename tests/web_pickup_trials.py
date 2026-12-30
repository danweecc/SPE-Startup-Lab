"""Exercise the web API with actual paired AUTO guests. No connected devices."""

import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from web_lab import Lab, catalog


def test_profile(name):
    lab = Lab()

    def send(op, **kw):
        return lab.handle(dict(op=op, **kw), None, 0, "")

    assert send("experimental", profile=name, pickup=True)["pickup"]
    send("restart")
    send("run", value=False)
    r = lab.r
    lab.advance(550)
    assert not r.g.frequency_khz and r.g.get(108) == 7140, name
    send("key", key=13)
    lab.advance(600)
    saved = bytes(r.m.ee)
    rows = []
    for case in ("peak", "slow", "blind", "counter_loss", "residual", "ignore", "both"):
        cfg = dict(
            delay=12,
            decay=3,
            an4=case not in ("blind", "both"),
            peak=case == "peak",
            counter=case not in ("counter_loss", "both"),
            residual=0.25 if case == "residual" else 0,
            ignore=case in ("ignore", "blind", "counter_loss", "both"),
        )
        send("pickup", **cfg)
        send(
            "signal",
            port=1,
            ant=1,
            watts=5,
            khz=7140,
            r=50,
            x=0,
            sequence=True,
            enabled=True,
            ptt=True,
        )
        lab.advance(220)
        s = send("poll")
        assert s["pickup"]["watts"] == 5 and r.g.get(110) == 3, (
            name,
            case,
            r.g.get(110),
            s["pickup"],
        )
        assert (
            bool(s["pickup"]["adc"]) == cfg["an4"]
            and bool(s["pickup"]["counter"]) == cfg["counter"]
        )
        send("release")
        lab.advance(8)
        assert send("poll")["pickup"]["watts"] == 5, (name, case)
        lab.advance(172)
        p = send("poll")["pickup"]
        assert p["mask"] == 3 and r.m.lines[5] & 2, (name, case, p)
        if case == "slow":
            assert (
                37 <= p["quiet"] <= 41
                and p["command"] > p["quiet"]
                and not p["contacts"]
                and not p["seen"]
            ), (name, case, p)
        elif case == "both":
            # A negative control. Both inputs lie, so loss of protection is expected.
            assert (
                p["watts"] == 5 and p["command"] is not None and p["commandW"] == 5
            ), p
            send("stopRF")
        elif case == "peak":
            assert (
                not p["watts"]
                and p["adc"]
                and p["command"] is None
                and p["contacts"] == 3
            ), p
        else:
            assert (
                p["watts"] == (0.25 if case == "residual" else 5)
                and p["seen"] & 1
                and p["command"] is None
                and p["contacts"] == 3
            ), (name, case, p)
            assert bool(p["seen"] & 2) == (case == "blind"), (name, case, p)
            send("stopRF")
        lab.advance(1600 if case == "peak" else 350)
        end = send("poll")["pickup"]
        assert (
            not end["contacts"]
            and not end["notice"]
            and not end["counter"]
            and not end["watts"]
        ), (name, case, end)
        rows.append(
            [
                name,
                case,
                *[
                    p[k]
                    for k in (
                        "watts",
                        "adc",
                        "counter",
                        "inhibit",
                        "quiet",
                        "command",
                        "commandW" if p["command"] is not None else "command",
                        "contacts",
                        "seen",
                    )
                ],
                end["contacts"],
                end["command"],
            ]
        )
    assert saved == bytes(r.m.ee)
    return rows


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    with open(sys.argv[1], "w", newline="") as f, ProcessPoolExecutor(7) as pool:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "profile case drive_W AN4 counter_kHz inhibit_ms quiet_ms command_ms command_W transfer_bits warnings final_bits final_command_ms".split()
        )
        for rows in pool.map(test_profile, [r["name"] for r in catalog()]):
            w.writerows(rows)
            f.flush()
