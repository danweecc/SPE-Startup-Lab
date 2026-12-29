"""One worker, comparison of telemetry and protection response for both schedulers."""
from web_atu_stress import run,ROOT,csv
import hashlib
name="08_06_26_A_V3.pk2"
if __name__=="__main__":
    with (ROOT/"evidence/web-uart-faults.csv").open("w",newline="") as f:
        writer=csv.writer(f)
        writer.writerow("event mask speed frames pulses latch_ms quiet_ms report_ms stream".split())
        reference={}
        for event in (False,True):
            at=None
            for mask in range(4):
                digest=hashlib.sha256()
                r=run(name,6,mask,at,receiver=digest.update,event_uart=event)
                at=int(r["inject_ms"]*2)
                row=[r[k] for k in ("frames","pulses","latched_ms","quiet_ms","reported_ms")]+[digest.hexdigest()]
                assert not any(r[k] for k in ("unsafe","overlap","cat_miss","bad","backlog","reassert","watchdog"))
                assert r["trip"]==mask and (not mask or not r["changed"])
                if not event:reference[mask]=row
                assert row==reference[mask]
                writer.writerow([event,mask,r["speed"],*row])
                f.flush()
