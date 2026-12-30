"""Exercise the web API with actual paired AUTO guests. No connected devices."""

import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from web_lab import Lab, catalog


def operating(name):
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
    return lab, send, r


def test_profile(name):
    lab, send, r = operating(name)
    saved = bytes(r.m.ee)
    rows = []
    for case in (
        "peak",
        "slow",
        "blind",
        "counter_loss",
        "residual",
        "ignore",
        "both",
        "both_decay",
        "both_residual",
        "late_loss",
        "unplugged",
    ):
        dual = case in ("both", "both_decay", "both_residual")
        cfg = dict(
            delay=12,
            decay=3,
            an4=not dual and case != "blind",
            peak=case == "peak",
            counter=not dual and case != "counter_loss",
            residual=0.25 if case in ("residual", "both_residual") else 0,
            ignore=case in ("ignore", "blind", "counter_loss", "both", "late_loss"),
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
        assert bool(s["pickup"]["seen"] & 16) == dual, (name, case, s["pickup"])
        if case == "late_loss":
            send("pickup", an4=False, counter=False)
        if case == "unplugged":
            send("pickup", disconnected=True)
        send("release")
        lab.advance(8)
        assert send("poll")["pickup"]["watts"] == 5, (name, case)
        lab.advance(172)
        p = send("poll")["pickup"]
        assert p["mask"] == 3 and r.m.lines[5] & 2, (name, case, p)
        if case in ("slow", "both_decay"):
            assert (
                37 <= p["quiet"] <= 41
                and p["command"] > p["quiet"]
                and not p["contacts"]
                and p["seen"] == (16 if dual else 0)
            ), (name, case, p)
        elif case == "unplugged":
            assert (
                not p["watts"]
                and not p["permit"]
                and p["seen"] & 8
                and p["command"] is None
                and p["contacts"] == 3
            ), p
            send("pickup", disconnected=False)
        elif case == "peak":
            assert (
                not p["watts"]
                and p["adc"]
                and p["command"] is None
                and p["contacts"] == 3
            ), p
        else:
            assert (
                p["watts"] == (0.25 if case in ("residual", "both_residual") else 5)
                and p["seen"] & 1
                and p["command"] is None
                and p["contacts"] == 3
            ), (name, case, p)
            assert bool(p["seen"] & 2) == (case == "blind"), (name, case, p)
            if dual or case == "late_loss":
                assert (
                    p["permit"] == 2
                    and p["seen"] & 8
                    and not p["adc"]
                    and not p["counter"]
                ), p
            send("stopRF")
        lab.advance(1600 if case == "peak" else 350)
        end = send("poll")["pickup"]
        assert (
            not end["contacts"]
            and not end["notice"]
            and not end["counter"]
            and not end["watts"]
        ), (name, case, end)
        assert (
            end["command"] is not None
            and end["commandW"] < 0.001
            and end["permit"] == 4
        ), end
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
                p["permit"],
                end["commandW"],
            ]
        )
    # Negative control, fixture fault only. A valid-looking stuck quiet
    # signal plus both dead primary inputs defeats the added interlock.
    original = r.pickup.sample

    def false_quiet(rig):
        original(rig)
        rig.m.port[2] = (rig.m.port[2] & ~6) | 4

    r.pickup.sample = false_quiet
    send("pickup", an4=False, counter=False, ignore=True)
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
    assert r.g.get(110) == 3 and r.pickup.actual == 5
    send("release")
    lab.advance(180)
    p = send("poll")["pickup"]
    assert p["command"] is not None and p["commandW"] == 5, p
    send("stopRF")
    lab.advance(350)
    end = send("poll")["pickup"]
    rows.append(
        [
            name,
            "false_quiet",
            p["watts"],
            p["adc"],
            p["counter"],
            p["inhibit"],
            p["quiet"],
            p["command"],
            p["commandW"],
            p["contacts"],
            p["seen"],
            end["contacts"],
            end["command"],
            4,
            end["commandW"],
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
            "profile case drive_W AN4 counter_kHz inhibit_ms quiet_ms command_ms command_W transfer_bits warnings final_bits final_command_ms permit final_command_W".split()
        )
        for rows in pool.map(test_profile, [r["name"] for r in catalog()]):
            w.writerows(rows)
            f.flush()
