"""Offline EFHW dual-processor comparison. Run from c-lab with simulator on PYTHONPATH."""
import csv
import sys
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from flash import stock_catalog
from sweep_pair import Sweep, jobs, stock_start, stock, replacement, swr

ROOT = Path(__file__).resolve().parents[1]
SWEEP = ROOT / "web/sweeps/EFHW.s1p"
BANDS = {7140:2, 14050:4, 14200:4, 50100:9, 1850:0, 3600:1, 5357:10,
         10120:3, 18100:5, 21200:6, 24920:7, 28400:8}
FIELDS = "id build engine khz R X bare state outcome ms final transitions bits writes first_ms L C side".split()


def batch(task):
    i, path, engine, folder = task
    if engine == "bundled":
        from build import image_dirs
        from web_builds import BUNDLED, folder as approved
        image_dirs.set({k:approved(BUNDLED) for k in ("1","2")})
    name = path.name
    sweep = Sweep(SWEEP)
    target = folder / f"{engine}-{i:02d}.csv"
    done = set()
    if target.exists():
        with target.open() as src:
            done = {int(x["khz"]) for x in csv.DictReader(src)}
    if done == set(BANDS):
        return i, engine
    saved = stock_start(next(jobs(path))) if engine == "stock" else None
    with target.open("a",newline="") as dst:
        writer = csv.writer(dst,lineterminator="\n")
        if not dst.tell():
            writer.writerow(FIELDS)
        for f, band in BANDS.items():
            if f in done:
                continue
            z = sweep.impedance(f)
            try:
                result = stock(saved,band,f,z) if saved else replacement(i,f,z,graphics=engine=='bundled')
            except Exception as exc:
                if "Could not verify ANT1" not in str(exc):
                    print(i,engine,f,repr(exc),flush=True)
                    continue
                result = ["","route-unverified"] + [""]*9
            writer.writerow([i,name,engine,f,round(z.real,5),round(z.imag,5),round(swr(z),4),*result])
            dst.flush()
    return i, engine


if __name__ == "__main__":
    extra, folder = map(Path,sys.argv[1:3])
    folder.mkdir(parents=True,exist_ok=True)
    files = {p.name:p for p in (ROOT/"firmware").rglob("*.pk?")}
    files[extra.name] = extra
    tasks = []
    for spec in reversed(stock_catalog()):
        i = spec["id"]
        p = files[spec["name"]]
        assert next(jobs(p))[0] == i
        tasks.append((i,p,"stock",folder))
        if i != 37:
            tasks.append((i,p,"auto",folder))
    if "--auto-only" in sys.argv:
        tasks = [(i,p,mode,folder) for i,p,e,folder in tasks if e=="auto"
                 for mode in ("auto","bundled")]
    elif "--bundled" in sys.argv:
        tasks = [(i,p,"bundled",folder) for i,p,e,folder in tasks if e=="auto"]
    with ProcessPoolExecutor(int(sys.argv[3])) as pool:
        for row in pool.map(batch,tasks):
            print(row,flush=True)
    for i,_,engine,_ in tasks:
        target = folder / f"{engine}-{i:02d}.csv"
        if len(target.read_text().splitlines()) != len(BANDS)+1:
            raise RuntimeError(f"Incomplete results in {target}. Check log and resume.")
