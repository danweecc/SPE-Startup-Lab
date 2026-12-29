"""Check the saved 37-profile, 10 second AUTO qualification matrix."""
import csv
from pathlib import Path

root=Path(__file__).resolve().parents[1]/"evidence"
with (root/"web-atu-stress.csv").open() as src:
    rows=list(csv.DictReader(src))
names={r["name"] for r in rows}
assert len(names)==37 and len(rows)==148
assert {(r["name"],int(r["mask"])) for r in rows}=={(n,m) for n in names for m in range(4)}
for r in rows:
    mask=int(r["mask"])
    assert all(int(r[k])==0 for k in "unsafe overlap cat_miss backlog bad tail saturated watchdog lcd_overrun reassert peer_fault".split()),r
    assert int(r["trip"])==mask and int(r["frames"])==int(r["requests"])>0,r
    assert int(r["cat_checks"])>0 and int(r["tune_frames"])>0,r
    if mask:
        assert int(r["main_fault"])==8 and int(r["changed"])==int(r["commits"])==0,r
        assert float(r["latched_ms"])<=.5 and float(r["off_ms"])<=.5 and float(r["quiet_ms"])<=1,r
        assert 0<float(r["reported_ms"])<=22,r
    else:
        assert float(r["seconds"])==10 and int(r["main_fault"])==0,r
        assert int(r["finished"])==int(r["multi"])==int(r["commits"])==8,r
print(len(names),"profiles passed")
for k in ["frames","cat_checks","pulses","commits","reported_ms","speed","peak_irqs"]:
    values=[float(r[k]) for r in rows if r[k] and (k not in ("pulses","speed") or r["mask"]=="0")]
    print(k,sum(values),min(values),max(values))
