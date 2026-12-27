"""End-to-end CAT trim trials with real guest UART, SPI, PTT and counter gates."""

from check_conflict import (
    Unified,
    transaction,
    Path,
    new_workspace,
    response,
    TemporaryDirectory,
    ProcessPoolExecutor,
    csv,
    sys,
)
from unified import CombinedServer
import counter_fit

REFS = (7100, 14100, 28500, 50100)


def injected(ref, t, step):
    return ref * 18000 // (18000 + t) // step * step


def trial(i):
    with TemporaryDirectory() as td:
        path = Path(td) / "station"
        new_workspace(path, i)
        before = transaction(path)[:3]
        r = Unified(path, True)
        r.frequency(14100)
        r.advance(180)
        server = CombinedServer(0, True)

        server.close()

        def restart():
            server.request(r, dict(action="start_fit"))

        def frame(ref):
            r.p.rx[1].extend(bytes.fromhex("fefe00a4040301fd") + response("ICOM", ref))

        def burst(ref, raw, change=None):
            r.frequency(raw)
            r.p.port[5] = 0
            if ref != 50100:
                r.advance(12)  # Also exercise simultaneous CAT and PTT at 50.1 MHz.
            if ref:
                frame(ref)
            r.advance(90)
            if change:
                r.frequency(change)
                r.advance(35)
            r.p.port[5] = 4096
            r.advance(15)
            return r.info()["calibration"]

        restart()
        frame(14100)
        r.advance(80)
        burst(None, 14100)
        burst(14100, 7100)
        burst(14100, 14150)
        s = burst(14100, 14100, 14104)
        assert (s["accepted"], s["rejected"]) == (0, 4), (i, s)
        for _ in range(4):
            s = burst(14100, 14100)
        assert s["accepted"] == 4 and s["suggestion"] is None, (i, s)
        r.advance(180)
        r.save_preferences(dict(r.prefs, counter_trim=3))
        for trim in (0, -10, 8):
            restart()
            for j, ref in enumerate(REFS):
                s = burst(ref, injected(ref, trim, r.mult))
                assert s["accepted"] == j + 1 and s["suggestion"] == (
                    trim if j == 3 else None
                ), (i, trim, s)
            assert r.prefs["counter_trim"] == 3
            r.advance(180)
        s = burst(28500, injected(28500, -8, r.mult))
        assert s["suggestion"] is None and not s["candidates"], s
        r.advance(180)
        restart()
        for ref in REFS:
            s = burst(ref, injected(ref, 8, r.mult))
        r.advance(180)
        r.save_preferences(dict(r.prefs, counter_trim=s["suggestion"]))
        r = Unified(path, True)
        r.frequency(injected(28500, 8, r.mult))
        r.advance(180)
        assert r.prefs["counter_trim"] == 8 and abs(r.get(1) - 28500) <= r.mult
        assert counter_fit.read(r)["accepted"] == 0 and transaction(path)[:3] == before
        return i, r.mult, 0, -10, s["suggestion"], r.get(1), "PASS"


if __name__ == "__main__":
    if len(sys.argv) == 1:
        print(trial(7))
    else:
        with (
            ProcessPoolExecutor(5) as pool,
            open(sys.argv[1], "w", newline="") as stream,
        ):
            w = csv.writer(stream)
            w.writerow("id step_khz zero negative positive reopened_khz result".split())
            for row in pool.map(trial, range(37)):
                w.writerow(row)
                stream.flush()
