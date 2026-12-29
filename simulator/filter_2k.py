"""2K SCE-PE000080 M1, sheet 4. Ideal 50 ohm two-port, no fitted losses."""
from math import isfinite, pi


def series(a,b):
    return a*b/(a+b)


# Each L is in uH. Shunts and the capacitors bridging individual Ls are pF.
# Cin, Lin, Ca, Lfirst, bridge1, Cmid, Lsecond, bridge2, Cout.
BANKS = (
    (0,0,40,.267,0,120,.200,0,40),
    (0,.060,88,.290,series(22,22),18+39*3,.267,series(82,82),18*3+22),
    (0,.290,117,.590,series(39,39),56*3+68,.456,series(100,100),117),
    (0,.153,100+47+22,.663,series(100,68),68+300,.594,series(180,220),47*3+39),
    (0,.363,328,1.27,series(82,100),600,.924,series(270,270),328),
    (0,.672,270*2+180,1.98,39*2,330*3+47,1.54,100*2,150*3+180),
    (990,1.62,990,3.62,series(330,220),330*5+150,3.09,220+180,990),
)


def scattering(code,khz):
    """Return S11 and S21, both ports referenced to 50 ohms."""
    if code not in range(7) or not isfinite(khz) or khz<=0:
        raise ValueError("Unknown filter or frequency")
    cin,lin,ca,l1,c1,cm,l2,c2,co=BANKS[code]
    s=2j*pi*khz*1000
    a,b,c,d=1,0,0,1
    for shunt,ind,bridge in ((cin,lin,0),(ca,l1,c1),(cm,l2,c2),(co,0,0)):
        y=s*shunt*1e-12
        a,c=a+b*y,c+d*y
        den=1+s*s*ind*bridge*1e-18
        if abs(den)<1e-14:
            # Open series branch at resonance. Retain the input reflection phase.
            return (a-50*c)/(a+50*c),0j
        z=s*ind*1e-6/den
        b,d=b+a*z,d+c*z
    total=a+b/50+50*c+d
    return (a+b/50-50*c-d)/total,2/total
