"""Join the supplemental probes to the fixed original direct-reference baseline."""
from collections import Counter
from pathlib import Path
import argparse
from fidelity_report import ROOT, read, save

KEY = 'id cpu offset size op'.split()


def resolve(folder):
    baseline = read(ROOT/'hardware/fidelity/unseen.csv')
    pending = {tuple(row[k] for k in KEY): row for row in baseline}
    if len(pending) != 963 or len(baseline) != len(pending):
        raise ValueError('Expected the 45-label baseline')
    result = []
    for filename, kind in [('live', 'paired'), ('cat', 'paired'), ('probe', 'isolated')]:
        for event in read(folder/(filename+'.csv')):
            key = tuple(event[k] for k in KEY)
            if key not in pending:
                continue
            ref = pending.pop(key)
            if event['pc'] not in ref['sites'].split() or int(event['hits']) <= 0:
                raise ValueError((key, event))
            result.append([*key, ref['register'], kind, event['phase'], event['pc'], event['hits']])
    if pending:
        raise ValueError(('Missing accesses', list(pending)[:10]))
    return sorted(result, key=lambda r: (int(r[0]), r[1], int(r[2],16), r[3:5]))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    args = parser.parse_args()
    rows = resolve(args.folder)
    print(Counter(row[6] for row in rows))
    save(args.folder/'resolved.csv', 'id cpu offset size op register mode phase pc hits', rows)
