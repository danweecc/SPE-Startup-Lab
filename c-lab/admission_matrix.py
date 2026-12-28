"""Run the original detector and admission routines for every distinct identity fixture."""
from concurrent.futures import ProcessPoolExecutor
import csv
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from core_matrix import jobs
from detector_fixtures import capture
from antenna_audit import audit


def run(task):
    job, identities = task
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        for identity in identities:
            capture((job, identity, root))
        rows = list(audit(job, root, trace_gate=True))
        assert len(rows) == 2*len(identities)
        return rows


if __name__ == '__main__':
    reference = {(x['build'],int(x['identity'])):int(x['limit'])
                 for x in csv.DictReader(open(sys.argv[3]))}
    tasks = [(j,[v for name,v in reference if name==j[1]]) for j in jobs(Path(sys.argv[1]))]
    with ProcessPoolExecutor(7) as pool, open(sys.argv[2],'w',newline='') as stream:
        for i,rows in enumerate(pool.map(run,tasks)):
            if not i:
                writer = csv.DictWriter(stream,sorted(rows[0]),lineterminator='\n')
                writer.writeheader()
            for row in rows:
                assert reference[row['file'],row['identity']]==row['limit']
                writer.writerow(row)
            stream.flush()
