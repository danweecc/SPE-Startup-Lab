"""Compare samples available to the processors with hidden contact truth."""
import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from switch_interrupt import trial

ROOT = Path(__file__).resolve().parents[1] / "hardware"


def inventory(file, name):
    result = {}
    with (ROOT / file).open(encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            group = result.setdefault(row["build"], set())
            cpu = row.get("cpu", row.get("side"))
            for token in row[name].split():
                group.add(cpu + "." + token)
    return result


def compare(i):
    def trace(case):
        samples = []
        network = None

        def observe(r):
            nonlocal network
            network = r.network, r.contacts.network
            samples.append((tuple(r.m.adc), tuple(r.p.adc),
                            r.m.port[0] & 0xc000,
                            tuple(sorted(r.m.port.items())),
                            tuple(sorted(r.p.port.items()))))

        result = trial((i, case), observe)
        return result, samples, network

    a, normal, (model, good) = trace("normal")
    b, stuck, (_, bad) = trace("stuck")
    assert a[0] == b[0] and not a[-4] and b[-4]
    assert len(normal) == len(stuck) == 540
    diffs = [sum(x[j] != y[j] for x, y in zip(normal, stuck)) for j in range(5)]
    assert good != bad
    # Arithmetic only. Do not rekey or change PA interlocks for this estimate.
    def reverse(load, cfg):
        l, c, side = cfg
        z = model(7160, load, l, c, side) if side is not None else load
        return round(72 * abs((z - 50) / (z + 50)))

    loads = [complex(r, x) for r in range(10, 151, 5) for x in range(-100, 101, 5)]
    gaps = [abs(reverse(z, good) - reverse(z, bad)) for z in loads]
    return [a[0], a[2], b[2], *diffs, a[-3], b[-3], a[-1], b[-1], str(good), str(bad),
            reverse(50, good), reverse(50, bad), len(gaps), gaps.count(0),
            sum(d <= 2 for d in gaps)]


if __name__ == "__main__":
    pins = inventory("port-study/port-sites.csv", "extracted_bits")
    adc = inventory("adc-survey.csv", "AN")
    assert len(pins) == 37 and pins.keys() == adc.keys()
    with ProcessPoolExecutor(5) as pool, open(sys.argv[1], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow("build normal_ms stuck_ms M_adc_diff P_adc_diff prot_diff M_port_diff P_port_diff normal_key stuck_key normal_W stuck_W normal_LCH stuck_LCH normal_rev50 stuck_rev50 grid equal within2 stock_PORT stock_AN".split())
        for row in pool.map(compare, range(37)):
            w.writerow(row + [" ".join(sorted(d[row[0]])) for d in (pins, adc)])
            f.flush()
