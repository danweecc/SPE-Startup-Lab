"""Sensitivity sweep. Crossing times exclude armature travel."""
import csv
from itertools import product
import sys
from coil_driver import Driver, Winding


def cycle(name, winding, boost):
    d = Driver(name, winding, boost=boost)
    d.on = True
    up, = d.advance(40)
    d.on = False
    down, = d.advance(80)
    return round(up[0],3), round(down[0]-40,3)


if __name__ == '__main__':
    with open(sys.argv[1],'w',newline='') as f:
        w = csv.writer(f,lineterminator='\n')
        w.writerow('coil ohm L_over_R_ms pickup dropout direct_on_ms direct_off_ms boost_on_ms boost_off_ms'.split())
        for k,r,t,p,d in product(('K3','K15'),(180,360,720),(.5,1,2),(.6,.7,.8),(.1,.2,.3)):
            spec = Winding(ohm=r,henry=t*r/1000,pickup=p,dropout=d)
            w.writerow([k,r,t,p,d,*cycle(k,spec,False),*cycle(k,spec,True)])
