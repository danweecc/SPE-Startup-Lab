"""Both AUTO panel builds on raw EFHW probe input at 7.025 MHz."""
from concurrent.futures import ProcessPoolExecutor
from efhw_bench import Sweep, SWEEP, replacement, csv, sys


def run(pair):
    i, graphics = pair
    z = Sweep(SWEEP).impedance(7025)
    return [i,int(graphics),*replacement(i,7025,z,graphics=graphics,stock_bridge="cpu1")]


if __name__=="__main__":
    with ProcessPoolExecutor(6) as pool, open(sys.argv[1],"w",newline="") as f:
        rows=list(pool.map(run,[(i,g) for i in range(37) for g in (False,True)]))
        w=csv.writer(f,lineterminator="\n")
        w.writerow("id graphics state outcome ms final transitions bits writes first_ms L C side".split())
        w.writerows(rows)
        assert all(a[2:]==b[2:] for a,b in zip(rows[::2],rows[1::2]))
        assert all(row[3]=="saved" for row in rows)
