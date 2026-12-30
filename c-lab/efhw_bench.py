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
    i, path, engine, folder, web_bridge, dynamic = task
    bands = {**BANDS,7025:2} if dynamic else BANDS
    graphical=engine in ("bundled","shared","normalized")
    if engine=="cpu1":
        graphical=True
    elif graphical:
        from build import image_dirs
        from web_builds import LEGACY, folder as approved
        image_dirs.set({k:approved(LEGACY) for k in ("1","2")})
    name = path.name
    sweep = Sweep(SWEEP)
    prefix = "stock-web" if engine=="stock" and web_bridge else engine
    target = folder / f"{prefix}-{i:02d}.csv"
    done = set()
    if target.exists():
        with target.open() as src:
            done = {int(x["khz"]) for x in csv.DictReader(src)}
    if done == set(bands):
        return i, engine
    saved = stock_start(next(jobs(path))) if engine == "stock" else None
    with target.open("a",newline="") as dst:
        writer = csv.writer(dst,lineterminator="\n")
        if not dst.tell():
            writer.writerow(FIELDS)
        for f, band in bands.items():
            if f in done:
                continue
            z = sweep.impedance(f)
            try:
                if saved:
                    result = stock(saved,band,f,z,web_bridge=web_bridge,
                                   response="combined" if dynamic else None)
                else:
                    bridge = engine if engine in ("shared","normalized") else None
                    if engine in ("cpu1","cpu1text"):
                        bridge = "cpu1"
                    result = replacement(i,f,z,graphics=graphical,stock_bridge=bridge,
                                         response_seed=1 if dynamic else None)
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
    for spec in reversed(stock_catalog()[:38]):
        i = spec["id"]
        p = files[spec["name"]]
        assert next(jobs(p))[0] == i
        tasks.append((i,p,"stock",folder))
        if i != 37:
            tasks.append((i,p,"auto",folder))
    dynamic="--dynamic" in sys.argv
    if dynamic and set(sys.argv[4:])-{"--stock-only","--dynamic"}:
        raise ValueError("The dynamic matrix includes the web bridge and raw AUTO pair")
    if dynamic:
        # A prior deterministic output directory has the same CSV schema.
        # Avoid treating any of those rows as completed dynamic trials.
        marker = folder/"dynamic-seed-1"
        if not marker.exists() and any(folder.glob("*-??.csv")):
            raise ValueError("Use a fresh directory for the dynamic comparison")
        marker.touch()
        tasks=[(i,p,"cpu1" if e=="auto" else e,folder) for i,p,e,folder in tasks]
    elif (folder/"dynamic-seed-1").exists():
        raise ValueError("Use --dynamic to resume a dynamic comparison")
    elif "--cpu1" in sys.argv:
        tasks=[(i,p,mode,folder) for i,p,e,folder in tasks if e=="auto"
               for mode in ("cpu1","cpu1text")]
    elif "--bridge-study" in sys.argv:
        tasks = [(i,p,mode,folder) for i,p,e,folder in tasks
                 for mode in (["stock"] if e=="stock" else ["shared","normalized","auto","bundled"])]
    elif "--shared" in sys.argv or "--normalized" in sys.argv:
        test="shared" if "--shared" in sys.argv else "normalized"
        tasks = [(i,p,test,folder) for i,p,e,folder in tasks if e=="auto"]
    elif "--auto-only" in sys.argv:
        tasks = [(i,p,mode,folder) for i,p,e,folder in tasks if e=="auto"
                 for mode in ("auto","bundled")]
    elif "--bundled" in sys.argv:
        tasks = [(i,p,"bundled",folder) for i,p,e,folder in tasks if e=="auto"]
    if "--stock-only" in sys.argv:
        tasks=[task for task in tasks if task[2]=="stock"]
    revised = "--web-bridge" in sys.argv or "--bridge-study" in sys.argv
    tasks=[(*task,revised or dynamic,dynamic) for task in tasks]
    with ProcessPoolExecutor(int(sys.argv[3])) as pool:
        for row in pool.map(batch,tasks):
            print(row,flush=True)
    for i,_,engine,_,_,_ in tasks:
        prefix = "stock-web" if engine=="stock" and (revised or dynamic) else engine
        target = folder / f"{prefix}-{i:02d}.csv"
        if len(target.read_text().splitlines()) != len(BANDS)+1+int(dynamic):
            raise RuntimeError(f"Incomplete results in {target}. Check log and resume.")
