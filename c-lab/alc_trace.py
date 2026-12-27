"""Compare stock CPU1 SPI1 pot commands against changed route words."""

from bias_probe import replay, jobs, Path, ProcessPoolExecutor
from radio_alc import RadioALC
import sys, csv, json
from continuous import PC, BASE


class SelectLog(dict):
    """Capture intermediate CPU1 LATG writes within a single simulation slice."""

    def __init__(self, m):
        super().__init__(m.lines)
        self.cpu = m
        self.writes = 0
        self.sites = set()
        self.levels = {self.get(6, 0) & 3}

    def __setitem__(self, k, v):
        if k == 6:
            self.writes += 1
            self.sites.add(hex(self.cpu.u.reg_read(PC) - BASE))
            self.levels.add(v & 3)
        super().__setitem__(k, v)


def run(args):
    job, mode = args
    radio = RadioALC("Connected" if mode == "feedback" else "Open cable")

    def observe(r, f, t):
        m = r.m
        if t is None:
            m.spi1 = []
            observe.start = m.now / 36000
            observe.drive = []
            observe.counts = []
            if mode == "pins":
                m.lines = SelectLog(m)
        elif t == "end":
            log = (
                dict(
                    stores=m.lines.writes,
                    levels=sorted(m.lines.levels),
                    sites=sorted(m.lines.sites),
                )
                if mode == "pins"
                else {}
            )
            return dict(
                **log,
                spi=[[ms - observe.start, hex(pc), hex(w)] for ms, pc, w in m.spi1],
                drive=observe.drive,
                counts=observe.counts,
            )
        elif f > 0 and mode not in ("control", "pins"):
            observe.counts.append([m.adcounts[x] for x in [0, 2, 4]])
            request = 65
            if mode == "return" and f == 7140 and 40 <= t < 150:
                request = 0
            watts = radio.step(0.5, request, 1, m.lines.get(6, 3), m.pots[0])
            m.adc[4] = radio.sample()
            if mode in ("step", "high"):
                if mode == "step":
                    m.adc[0] = m.adc[2] = 0 if f == 7140 and 40 <= t < 150 else 250
                m.adc[4] = 0 if mode == "step" and f == 7140 and 40 <= t < 150 else 1023
            else:
                observe.drive.append(round(watts, 3))

    result = replay((job, "control"), observe)
    result["case"] = mode
    return result


def rows(result):
    for p in result["phases"]:
        if p["khz"] not in (7140, 7160):
            continue
        edges = p["edges"]
        changes = [b[0] for a, b in zip(edges, edges[1:]) if a[6:9] != b[6:9]]
        writes = [
            (t, pc, int(w, 16) & 255)
            for t, pc, w in p["spi"]
            if int(w, 16) & 0xF100 == 0x1100
        ]
        select = sorted({e[9] for e in edges})
        first, last = (changes[0], changes[-1]) if changes else (None, None)
        samples = p["drive"][int(2 * first) : int(2 * last) + 1] if changes else []
        counts = p.get("counts", [])

        def conversions(ch):
            if counts and changes:
                return (
                    counts[int(2 * last)][ch] - counts[max(0, int(2 * first) - 1)][ch]
                )

        yield dict(
            stores=p.get("stores"),
            levels=" ".join(map(str, p.get("levels", []))),
            sites=" ".join(p.get("sites", [])),
            an0=conversions(0),
            an2=conversions(1),
            an4=conversions(2),
            id=result["id"],
            build=result["build"],
            case=result["case"],
            khz=p["khz"],
            first=first,
            last=last,
            rg=" ".join(map(str, select)),
            p0_start=edges[0][10],
            p0_end=edges[-1][10],
            writes=len(writes),
            pc=" ".join(sorted({x[1] for x in writes})),
            times=" ".join(str(x[0]) for x in writes),
            codes=" ".join(str(x[2]) for x in writes),
            warning=p["warning"],
            min_drive=min(samples, default=None),
            max_drive=max(samples, default=None),
        )


if __name__ == "__main__":
    root, out = sys.argv[1:3]
    cases = [
        (j, k)
        for j in jobs(Path(root))
        for k in (sys.argv[3:] or ("control", "feedback", "open", "return"))
    ]
    with (
        ProcessPoolExecutor(4) as pool,
        open(out + ".jsonl", "w") as raw,
        open(out + ".csv", "w", newline="") as data,
    ):
        writer = None
        for result in pool.map(run, cases):
            print(json.dumps(result), file=raw, flush=True)
            for row in rows(result):
                if not writer:
                    writer = csv.DictWriter(data, fieldnames=list(row))
                    writer.writeheader()
                writer.writerow(row)
            data.flush()
