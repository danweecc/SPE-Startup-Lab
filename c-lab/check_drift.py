"""Guest CPU1 confidence and clock simulations on replacement profiles."""

from check_counter_fit import (
    Unified,
    CombinedServer,
    TemporaryDirectory,
    Path,
    transaction,
    new_workspace,
    ProcessPoolExecutor,
    response,
    csv,
    sys,
)
from counter_fit import read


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
        offset = 32 if i % 2 == 0 else -32
        server.request(
            r,
            dict(
                action="start_fit", statistical=True, offset=offset, slope=0.2, jitter=2
            ),
        )
        r.clock.rng.seed(3700 + i)

        def burst(freq, mode, temp):
            r.frequency(freq)
            r.m.adc[5] = round(temp * 3)
            r.p.port[5] = 0
            if mode is not None:
                r.p.rx[1].extend(bytes.fromhex("fefe00a404") + bytes([mode, 1, 253]))
            r.p.rx[1].extend(response("ICOM", freq))
            r.advance(100)
            r.p.port[5] = 4096
            r.advance(10)
            return read(r)

        for m in [None, 0, 1, 2, 99]:
            s = burst(14100, m, 25)
        assert s["rejected"] == 5 and not s["accepted"], (i, s)
        for j in range(24):
            s = burst([14100, 21200, 28500, 50100][j % 4], [3, 5, 4][j % 3], 25 + j)
            assert s["accepted"] == j + 1, (i, j, s)
            if j < 11:
                assert s["fine"] is None
        true = -(offset + 2.3)
        delta = round(s["ppm"] - true, 2)
        assert s["fine"] is not None and abs(delta) < 12, (i, delta, s)
        assert r.prefs["fine_ppm"] is None
        r.advance(180)
        r.save_preferences(dict(r.prefs, fine_ppm=s["fine"]))
        r = Unified(path, True)
        r.frequency(50100)
        r.advance(180)
        assert r.get(1) == round(50100 * (1 + s["fine"] / 1e6)), (i, s, r.get(1))
        assert transaction(path)[:3] == before
        return (
            i,
            r.mult,
            offset,
            true,
            s["fine"],
            s["margin"],
            delta,
            abs(delta) <= s["margin"],
            r.get(1),
            "PASS",
        )


if __name__ == "__main__":
    if len(sys.argv) == 1:
        print(trial(7))
    else:
        with (
            ProcessPoolExecutor(5) as pool,
            open(sys.argv[1], "w", newline="") as stream,
        ):
            w = csv.writer(stream)
            w.writerow(
                "id step_khz offset_ppm target_ppm fine_ppm margin_ppm error_ppm covered reopened_khz result".split()
            )
            for row in pool.map(trial, range(37)):
                w.writerow(row)
                stream.flush()
