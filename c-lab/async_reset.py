"""Counterfactual independent relay hold. No pin connection is assumed."""
import sys,csv
from concurrent.futures import ProcessPoolExecutor
from budget_rf import trial
from relay_bank import Contacts,Timing


class Hold:
    def __init__(self,peak_hold=True):
        self.peak_hold=peak_hold
        self.contacts=Contacts(Timing(5,3,.5))
        self.contacts.actual.update({1:True,2:True})
        self.since=None
        self.exposed=0
        self.first=None
        self.released=False

    def sample(self,t,command,drive,forward,peak):
        if t<0:return
        if drive or forward or (peak and self.peak_hold):
            self.since=None
        elif self.since is None:
            self.since=t
        if self.since is not None and t-self.since>=2:
            self.released=True
        # Latch out re-key until an independent reset sequence. Only a
        # requested release may propagate once quiet. No automatic pickup.
        if self.released:
            for b in (1,2):
                if not command&b:self.contacts.set(t,b,False)
        n=len(self.contacts.history)
        self.contacts.advance(t)
        if n!=len(self.contacts.history):
            if self.first is None:self.first=t
            self.exposed+=int(bool(drive or forward))


def run(task):
    h,fast=Hold(),Hold(False)
    def sample(*args):
        h.sample(*args)
        fast.sample(*args)
    r=trial(task,observer=sample)
    assert r[10] and not h.exposed and not fast.exposed,(task,r,h.exposed,fast.exposed)
    return r[:8]+[h.first,len(h.contacts.history),h.exposed,fast.first,len(fast.contacts.history),fast.exposed,r[9],r[10]]


if __name__=='__main__':
    with ProcessPoolExecutor(6) as p,open(sys.argv[1],'w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('id fault responsive bias_off_ms quiet_ms edge_ms edges drive_at_edge_W held_edge_ms held_edges held_exposures fast_edge_ms fast_edges fast_exposures final_command ee_equal'.split())
        for row in p.map(run,[(i,k,o) for i in range(37) for k in ('reset1','reset2') for o in (0,1)]):
            w.writerow(row)
            f.flush()
