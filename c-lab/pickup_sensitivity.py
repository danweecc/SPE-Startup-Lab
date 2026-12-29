"""Small-signal sensitivity sweep. Unknown board parameters are explicit."""
import csv
from pathlib import Path
from math import pi,sqrt
from input_envelope import _reference,envelope
from analog_rf import adc

# Hypothetical single-ended gain, pole MHz, shunt pF and required peak V
CASES={'A':(5,40,20,.6),'B':(10,60,10,.4),'C':(20,90,5,.2)}


def crossing_w(mhz,case):
    gain,pole,cap,margin=CASES[case]
    omega=2*pi*mhz*1e6
    # Loaded FREQ_PW_IN voltage, inferred from the nominal D11 fit.
    tap=_reference(1e-6,.04)/sqrt(50)
    z=1/(1/1500+1j*omega*cap*1e-12)
    coupling=abs(z/(510+1/(1j*omega*100e-9)+z))
    bias=1/(1/2490+1/2210)
    out=abs(bias/(bias+20+1/(1j*omega*100e-9)))
    return (margin*sqrt(1+(mhz/pole)**2)/(tap*coupling*gain*out))**2


if __name__=='__main__':
    with (Path(__file__).resolve().parents[1]/'hardware/bounds-study/pickup.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('scenario MHz gain pole_MHz pF margin_V crossing_mW AN4'.split())
        for key,params in CASES.items():
            for freq in (1.85,3.6,5.35,7.14,10.1,14.05,18.1,21.2,24.9,28.5,50.5,70.2):
                x=crossing_w(freq,key)
                w.writerow([key,freq,*params,round(x*1000,4),adc(envelope(x))])
