"""Counterfactual reset fixture. No such K3 latch is established on an SPE board."""
import csv
import sys
from math import isfinite
from radio_alc import Transceiver
from transfer_retention import Transfer
from coil_driver import Winding


class ResetHold:
    """Independently powered, initially keyed. One-way release, no re-arm."""
    def __init__(self, dwell_ms=2):
        if not isfinite(dwell_ms) or dwell_ms<=0:
            raise ValueError('Invalid dwell')
        self.dwell = dwell_ms
        self.clear_since = self.released = None
        self.last = 0

    def sample(self,t,*,ptt,quiet):
        if not isfinite(t) or t < self.last:
            raise ValueError('Non-monotonic time')
        self.last=t
        if self.released is None:
            if ptt is not False or quiet is not True:
                self.clear_since=None
            elif self.clear_since is None:
                self.clear_since=t
            elif t-self.clear_since>=self.dwell:
                self.released=t
        return self.released is None


def scenario(case,mute):
    """Observe incident drive just upstream of K3. All constants are fixtures."""
    hold=ResetHold()
    transfer=Transfer('low',winding=Winding())
    tx=Transceiver(inhibit_ms=2,fall_ms=1,overshoot=0,ignore=case in
                   ('ignored','false_clear','manual_unkey','return','rail_loss'))
    watts=tx.step(20,10,False)
    edge_power=None
    for n in range(501):
        t=n/10
        # Separate the PTT indication from persistent or returning RF.
        requested=0 if case in ('manual_unkey','return') and t>=10 else 10
        if case=='return' and t>=25:
            requested=10
        if n:
            watts=tx.step(.1,requested,t-.1+1e-9>=mute)
        quiet=watts<.001
        if case=='invalid': quiet=None
        if case=='false_clear': quiet=True
        retain=hold.sample(t,ptt=t<10 or case=='held_ptt',quiet=quiet)
        if case=='rail_loss':
            # Loss of latch control alone, with the winding supply intact.
            retain=False
        transfer.sample(t,'H' if retain else 'L',1)
        if transfer.first(2) is not None and edge_power is None:
            edge_power=round(watts,6)
    edge=transfer.first(2)
    return [case,mute,hold.released,None if edge is None else round(edge,3),edge_power]


if __name__=='__main__':
    with open(sys.argv[1],'w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('case mute_ms hold_release_ms k3_ms incident_W'.split())
        for mute in (2,2.5,3):
            for case in 'normal ignored held_ptt invalid manual_unkey false_clear return rail_loss'.split():
                w.writerow(scenario(case,mute))
