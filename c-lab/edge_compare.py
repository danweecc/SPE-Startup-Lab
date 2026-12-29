"""Ideal gate timing at 7.14 MHz. Sweep each microsecond of one full period."""
from pathlib import Path
from math import ceil
import csv
from statistics import median

OUT=Path(__file__).resolve().parents[1]/'hardware'/'bounds-study'


def sweep(gate,length,method):
    period=gate+gate//8
    lag=[]
    for t in range(period):
        detected=None
        # Worst initial phase of the effective /8 rising edge, nominal clock.
        for origin in (0,period,2*period):
            edge=max(t,origin)+4/7.14
            end=origin+gate
            if edge>t+length or edge>end:
                continue
            if method=='first':
                detected=edge+45/72
            elif method=='poll':
                # Read every half millisecond including immediately before reset.
                detected=ceil(edge/500)*500
            else:
                detected=end
            break
        if detected is not None:
            lag.append(detected-t)
    return [gate,length,method,period,len(lag),round(median(lag),3),round(max(lag),3),
            sum(x<=length for x in lag)]


if __name__=='__main__':
    with (OUT/'ic1-latency.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('gate_us burst_us method trials detected median_us max_us during'.split())
        for gate in (4000,8000):
            for length in (200,1000,3000,24000):
                for method in ('first','poll','completed'):
                    w.writerow(sweep(gate,length,method))
