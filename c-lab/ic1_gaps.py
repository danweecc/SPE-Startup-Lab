"""Synthetic interrupted carrier. No audio, CAT or real device."""
from ic1_capture import OUT,ProcessPoolExecutor,jobs,Path,csv,sys,keyed
from rf_gate import Checkpoint
from analog_rf import Peak,adc
from input_envelope import envelope

def run(job):
    _,name,*_=job
    with (OUT/'ic1.csv').open() as f:
        row=next(r for r in csv.DictReader(f) if r['build']==name)
    flag,word=[int(row[k],16) for k in ('valid','frequency')]
    r=keyed(job)
    m=r.m
    saved=Checkpoint(r)
    out=[]
    for mode in ('normal','no_ic1'):
        saved.restore()
        if mode=='no_ic1':
            # Fault injection at IC1 input only. Preserve RD0 and TMR4.
            original=m.flag
            def filtered(reg,mask):
                if (reg,mask)==(0x81030,32):
                    m.ic1_after=False
                    return
                return original(reg,mask)
            m.flag=filtered
        with r.cores(False):
            r.plant.forward=False
            for _ in range(320):r.step()
            peak=Peak()
            r.plant.khz=7140
            for n,(length,gap) in enumerate([(40,1),(13,2),(8,5),(2,9),(22,15),(55,40),(25,100),(35,300)]):
                irq=m.irqs[5]
                on=[]
                off=[]
                for j in range((length+gap)*10):
                    drive=j<length*10
                    r.plant.forward=drive
                    m.adc[4]=adc(peak.step(envelope(1) if drive else 0,.1))
                    r.step()
                    (on if drive else off).append((m.u.mem_read(flag,1)[0],
                        int.from_bytes(m.u.mem_read(word,4),'little'),m.c.get(0x1f800c10)))
                out.append([name,mode,n,length,gap,m.irqs[5]-irq,
                    sum(bool(x[2]) for x in on),sum(x[1]==7140 for x in on),
                    sum(not x[0] for x in off),sum(not x[1] for x in off),m.adc[4]])
    return out

if __name__=='__main__':
    with ProcessPoolExecutor(6) as pool,(OUT/'gaps.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('build mode segment on_ms gap_ms irq_services counting exact valid_low khz_zero peak_end'.split())
        for rows in pool.map(run,jobs(Path(sys.argv[1]))):
            w.writerows(rows)
            f.flush()
