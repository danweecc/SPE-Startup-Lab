"""Offline load matrix for the supervised pulsed source."""

from pulse_trials import (
    Path,
    ProcessPoolExecutor,
    Pulse,
    TemporaryDirectory,
    Unified,
    VirtualPA,
    catalog,
    csv,
    new_workspace,
    sys,
    uart,
)

from plant import swr


def tasks():
    with open(Path(__file__).resolve().parents[1] / "evidence/tr0003-bands.csv") as f:
        loads = {
            int(r["kHz"]): complex(float(r["R"]), float(r["X"]))
            for r in csv.DictReader(f)
            if r["side0"] == "source"
        }
    for i in range(37):
        for freq in (14050, 7148):
            yield i, freq, loads[freq], "TR0003"
    for freq, z in loads.items():
        if freq not in (14050, 7148):
            yield 7, freq, z, "TR0003"
    for z in (50 + 0j, 20 - 25j, 25 + 25j, 100 - 50j, 10 + 90j, 200 - 60j, 5 - 5j):
        yield 7, 14050, z, "synthetic"


def trial(task):
    i, f, z, source = task
    with TemporaryDirectory() as td:
        p = Path(td) / "db"
        new_workspace(p, i)
        name = catalog()[i]["name"]
        r = Unified(p, True)
        r.load = z
        r.frequency(f)
        r.advance(180)
        r.pa = VirtualPA(name, 8, 0.5, 25, supervised=True)
        r.pa.bridge = True
        r.pulse_source = q = Pulse("normal")
        r.advance(90)
        r.rf_monitor.events.clear()
        start = r.time
        uart(r, 9)
        for j in range(10000):
            r.step()
            assert (
                not r.pa.output["bias"] and not r.pa.output["watts"] and r.get(988) == 3
            )
            if not r.get(109) and (q.count or j > 80):
                break
            if r.mode == "FAULT":
                break
        elapsed = r.time - start
        mode = r.mode
        n = len(r.rf_monitor.events)
        probes = r.get(84)
        l, c, h = r.contacts.network
        match = swr(r.network(f, z, l, c, h)) if h is not None else None
        r.advance(350)
        assert not q.overlap and not r.get(1020)
        saved = r.snapshot[1]
        return [
            name,
            source,
            f,
            z.real,
            z.imag,
            round(swr(z), 4),
            mode,
            elapsed,
            probes,
            q.count,
            q.on / 2,
            n,
            q.overlap,
            saved,
            l,
            c,
            h,
            round(match, 4) if mode == 'STANDBY' and match else "",
            r.m.report()["fault"],
        ]


if __name__ == "__main__":
    with ProcessPoolExecutor(7) as pool, open(sys.argv[1], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "build source kHz R X bare_swr mode elapsed_ms probes pulses carrier_ms commands overlap revision L C side final_swr fault".split()
        )
        for row in pool.map(trial, tasks()):
            w.writerow(row)
            f.flush()
