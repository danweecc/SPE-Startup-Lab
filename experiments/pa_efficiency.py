"""Read-only analysis of SPE-dash thermal CSV exports, no device access."""
import argparse
import csv
import math
from collections import Counter, defaultdict
from statistics import median

KEYS = "model firmware band input antenna level".split()
REQUIRED = set(KEYS + "elapsed_ms online operate tx forward_W V A swr_ant warning alarm".split())


def analyze(rows):
    groups = defaultdict(list)
    rejected = Counter()
    history = []
    previous = None
    for row in rows:
        key = tuple(row[k] for k in KEYS)
        try:
            t, watts, volts, amps, swr = [float(row[k]) for k in
                                          ("elapsed_ms","forward_W","V","A","swr_ant")]
            good = all(math.isfinite(v) and v > 0 for v in (watts,volts,amps,swr))
            good &= math.isfinite(t) and t >= 0 and 1 <= swr <= 1.5
        except (ValueError, TypeError):
            good = False
        if not good:
            rejected["invalid or unmatched"] += 1
            history.clear()
            continue
        if any(row[k]!="true" for k in ("online","operate","tx")) or any(
                str(row[k]).strip().lower() not in ("","none","0","-") for k in ("alarm","warning")):
            rejected["inactive or alarm"] += 1
            history.clear()
            continue
        dc = volts*amps
        if not math.isfinite(dc) or watts>=dc:
            rejected["inconsistent power"] += 1
            history.clear()
            continue
        if history and (key != previous or not 500 <= t-history[-1][0] <= 2000):
            history.clear()
        previous = key
        history.append((t,watts,dc))
        history = history[-3:]
        if len(history)<3:
            rejected["settling"] += 1
            continue
        if any(max(v)>1.05*min(v) for v in list(zip(*history))[1:]):
            rejected["unstable"] += 1
            continue
        groups[key+(int(watts//100)*100,)].append((watts,volts,amps,100*watts/dc))
    return groups,rejected


def report(groups):
    for key, samples in sorted(groups.items()):
        yield [*key,len(samples),*(round(median(col),3) for col in zip(*samples))]


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input")
    args=parser.parse_args()
    with open(args.input,encoding="utf-8-sig",newline="") as stream:
        rows=csv.DictReader(stream)
        if not REQUIRED.issubset(rows.fieldnames or []):
            parser.error("Expected a SPE-dash thermal CSV")
        groups,rejected=analyze(rows)
    import sys
    print("Excluded",dict(rejected),file=sys.stderr)
    writer=csv.writer(sys.stdout,lineterminator="\n")
    writer.writerow(KEYS+["bucket_W","samples","median_W","median_V","median_A","apparent_percent"])
    writer.writerows(report(groups))
