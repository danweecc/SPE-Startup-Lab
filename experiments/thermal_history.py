"""Cross-check decoded CPU1 thermal profiles against the guard survey."""
import csv
from datetime import datetime
from hashlib import sha256
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "simulator"))
from core_matrix import jobs
from observer import profile


def history():
    with (ROOT / "evidence/history-guards.csv").open() as src:
        guards = {r["file"]: int(r["thermal_trip"]) for r in csv.DictReader(src)}
    rows = []
    for _, name, blob, _ in jobs(ROOT / "firmware"):
        date = datetime.strptime(name[:8], "%d_%m_%y").date()
        limits = profile(sha256(blob).hexdigest())["limits"]
        assert limits[2] == guards.pop(name), name
        rows.append([name[-3:], date, name, *limits])
    assert not guards and len(rows) == 37
    return sorted(rows)


if __name__ == "__main__":
    data = history()
    with (ROOT / "evidence/thermal-history.csv").open("w", newline="") as dest:
        writer = csv.writer(dest, lineterminator="\n")
        writer.writerow("family date build mid low trip clear".split())
        writer.writerows(data)
