"""Offline paired traces of original comparator qualification. No guest state edits."""
from concurrent.futures import ProcessPoolExecutor
import csv, sys
from pathlib import Path
from core_matrix import jobs
from rx28 import configured
from checkpoint import Checkpoint

ROOT=Path(__file__).resolve().parents[1]


def rows(path):
    with (ROOT/path).open() as f:
        return list(csv.DictReader(f))


def trial(job):
    i,name,a,_=job
    ref=rows("evidence/history-guards.csv")[i]
    assert ref['file']==name
    fault=int(ref['fault'],0)
    sites=rows("hardware/port-study/port-sites.csv")
    r=configured(job,cat=False,tuner=True)
    m,p=r.m,r.p
    m.adc[5]=p.adc[0]=p.adc[8]=75
    p.adc[1:3]=[500,512 if name.endswith(('pk4','pk5')) else 0]
    with r.cores(False):
        r.advance(2800)
        if "CAT NONE" in " ".join(m.screen()):
            r.advance(9000)
        r.press(13)
        r.advance(r.time+800)
        r.setptt(1)
        r.advance(r.time+101)
    assert not m.lines[5]&2 and not m.c.get(fault)&3
    cp=Checkpoint(r)
    def gp(pc):
        return (0x8170+int.from_bytes(a[pc:pc+2],'little'))&65535
    results=[]
    for pin in (14,15):
        pcs=sorted(int(x['site'],0) for x in sites if x['cpu']=='M' and x['build']==name and x['extracted_bits']==f'RA{pin}')
        assert len(pcs)==4
        base=(gp(int(ref["drive"],0)+12)&~1) if pin==14 else gp(pcs[0]-12)-2
        if pin==15:
            # Independent cross-check against the SH which arms the timer.
            store=next(j for j in range(pcs[0],pcs[0]+64,4)
                       if int.from_bytes(a[j:j+4],"little")>>26==41)
            assert gp(store)==base+4,(name,hex(store),hex(base))
        for case in (['brief','hold','detectors'] if pin==14 else ['brief','hold','reverse','combined','forward','forward_only']):
            cp.restore()
            line='Drive trip' if pin==14 else 'SWR trip'
            if case not in ('reverse','forward_only'):
                r.board.faults.add(line)
            if case=='detectors':
                m.adc[:5]=[180,8,180,8,100]
            if case in ('reverse','combined'):
                m.adc[:4]=[350,160,350,0]
            if case in ('forward','forward_only'):
                m.adc[:4]=[350,8,350,0]
            peak=gap=0
            events={}
            with r.cores(False):
                for t in range(1,3601):
                    if case=='brief' and t==81:
                        r.board.faults.discard(line)
                    r.step()
                    expected=case not in ("reverse","forward_only") and (case!="brief" or t<=80)
                    assert bool(m.port[0]&(1<<pin))!=expected
                    ms=t/2
                    timer=m.c.get(base+4)&65535
                    clear=m.c.get(base+2)&65535
                    if t<=80:
                        peak=max(peak,timer)
                    if t==80:
                        remain=timer
                    if t==82:
                        gap=clear
                    if timer:events.setdefault('armed',ms)
                    if m.c.get(fault)&(2 if pin==14 else 1):events.setdefault('fault',ms)
                    if m.lines[5]&2:events.setdefault('rf1',ms)
                    if not m.lines[3]&64:events.setdefault('rd6',ms)
                    if t>160 and 'rf1' in events and 'fault' in events and 'rd6' in events:break
                    if case=='brief' and t>max(240,2*(gap+60)):break
            if pin==14:
                assert peak in (80,100,200,1000)
                if case=="brief":
                    assert "fault" not in events and "rf1" not in events
                else:
                    assert "rf1" in events and "fault" in events
            if case=="combined":
                assert "rf1" in events and "fault" in events
            results.append([i,name,pin,case," ".join(map(hex,pcs)),hex(base),hex(fault),peak,remain,gap,
                            *[events.get(k,'') for k in ('armed','fault','rf1','rd6')]])
    return results


if __name__=='__main__':
    with ProcessPoolExecutor(6) as pool,open(sys.argv[2],"w",newline="") as f:
        w=csv.writer(f,lineterminator="\n")
        w.writerow("profile build pin case read_sites state fault_word peak_40 remaining_40 clear_41 armed_ms fault_ms rf1_ms rd6_ms".split())
        for result in pool.map(trial,jobs(Path(sys.argv[1]))):
            w.writerows(result)
            f.flush()
