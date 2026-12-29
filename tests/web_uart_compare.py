"""Compare timed UART delivery in AUTO with and without CPU2 idle coalescing."""
import hashlib
from web_atu_stress import run,catalog,ROOT,ProcessPoolExecutor,csv

def trial(name):
    rows=[]
    for event in (False,True):
        digest=hashlib.sha256()
        row=run(name,2,event_uart=event,receiver=digest.update)
        rows.append((row,digest.hexdigest()))
    (a,x),(b,y)=rows
    diff=" ".join(k for k in a if k not in ("speed","p95_ms","max_ms") and a[k]!=b[k])
    return [name,a["speed"],b["speed"],a["frames"],b["frames"],b["cat_miss"],b["bad"],b["backlog"],x==y,diff,b["coalesced"]]
if __name__=="__main__":
    with ProcessPoolExecutor(5) as pool,open(ROOT/"evidence/web-uart-compare.csv","w",newline="") as out:
        w=csv.writer(out)
        w.writerow("name fixed event fixed_frames event_frames misses bad backlog same_stream changed coalesced".split())
        for row in pool.map(trial,[p["name"] for p in catalog()]):
            w.writerow(row)
            out.flush()
            assert row[-3] and not row[-2] and row[-1]>0 and row[3]==row[4]==130 and not any(row[5:8]),row
