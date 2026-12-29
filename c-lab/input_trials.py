"""Counter/AN4 cross-check study. Requires replacement guests only."""
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import csv
from autonomous import Pair
from oscillator import PLL
from analog_rf import AnalogRF,adc
from input_envelope import envelope
from input_history import InputHistory,assess

OUT=Path(__file__).resolve().parents[1]/'hardware/bounds-study'


def trial(i):
    rows=[]
    for case in ('healthy','carrier_ended','counter_loss','an4_loss','shared_loss',
                 'shared_with_output','no_drive'):
        r=Pair(i,graphics=True,journal=True,events=True,clocks=(PLL(ppm=-30),PLL(ppm=30)))
        r.frequency_khz=0
        r.advance(420)
        d=AnalogRF()
        d.input_diode()
        h=InputHistory()
        if case=='carrier_ended':
            d.step(0,0,0,1,40)
        r.frequency_khz=14050 if case in ('healthy','an4_loss') else 0
        drive=0 if case in ('no_drive','carrier_ended') else 1
        shared=case.startswith('shared')
        samples=[]
        for _ in range(80):
            v=d.step(1 if case=='shared_with_output' else 0,0,0,0 if shared else drive,.5)
            r.m.adc[:5]=v[:5]
            r.m.adc[8]=v[5]
            if case=='an4_loss':
                r.m.adc[4]=0
            r.advance(1)
            samples.append(h.sample(r))
            assert not r.contacts() and r.m.lines[5]&2
        valid=[s for s in samples if s is not None]
        assert valid and not r.m.report()['fault'] and not r.p.report()['fault'],(i,case)
        rows.append([i,case,drive,len(valid),sum(s[0] for s in valid),
                     max(s[1] for s in valid),sum(s[2] for s in valid),assess(samples)])
    return rows


def main():
    with (OUT/'diode.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('Is_uA slope_mV input_uW mV AN4'.split())
        for leakage in (.1,1,5):
            for slope in (30,40,50):
                for uw in (0,60,100,300,500,1000,2000,3000,5000,10000,30000,100000,1000000,50000000,85000000):
                    v=envelope(uw/1e6,leakage/1e6,slope/1000)
                    w.writerow([leakage,slope,uw,round(1000*v,5),adc(v)])
    with ProcessPoolExecutor(6) as pool,(OUT/'input-history.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('id case drive_W valid moving peak4 downstream assessment'.split())
        for rows in pool.map(trial,range(37)):
            w.writerows(rows)
            f.flush()


if __name__=='__main__':
    main()
