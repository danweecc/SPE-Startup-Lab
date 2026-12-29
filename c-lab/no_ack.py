"""Offline standby observation. Inputs never supply a fabricated mute reply."""
from concurrent.futures import ProcessPoolExecutor
from math import sin,pi
import csv,sys
from autonomous import Pair
from analog_rf import Peak,adc
from capture_load import OUT
from settings import edit_image
from cat_compare import response

CASES='vanished cw ssb digital residual return stuck_an4 stuck_counter common_loss ptt1 overlap cat'.split()

def amplitude(case,t):
    if case=='cw':
        return max(0,min(1,t/3,(60-t)/3,(180-t)/3)) if t<60 else max(0,min(1,(t-120)/3,(180-t)/3))
    if case=='ssb':
        if 65<=t<97 or t>=160:return 0
        return abs(.58*sin(2*pi*.39*t)+.28*sin(2*pi*.83*t)+.14*sin(2*pi*1.61*t))*(.65+.35*sin(2*pi*.011*t))
    if case=='digital':return max(0,min(1,t/4,(175-t)/4))
    if case=='return':return float(t<72 or 81<=t<151)
    if case in ('stuck_an4','stuck_counter','common_loss'):return float(t<170)
    if case=='residual' and 72<=t<170:return .02
    return float(t<72)

def trial(job):
    i,case,pickup=job
    r=Pair(i,graphics=True,journal=True,rf_pickup=pickup)
    r.frequency_khz=0
    m=r.m
    if case in ('cat','preselect'):
        m.ee[:]=edit_image(i,bytes(m.ee),dict(cat1=dict(radio='ICOM',baud=9600)))[0]
    r.advance(480)
    saved=bytes(m.ee)
    peak=Peak()
    writes=[]
    write=m.i2c.write
    def observe(t,x):
        if len(x)>=3 and x[0]>>1 in (32,33,34) and x[1] in (18,19):
            writes.append((t,bytes(x)))
        write(t,x)
    m.i2c.write=observe
    start=r.n*500
    def feed(r,us):
        t=(us-start)/1000
        a=0 if case=='preselect' else amplitude(case,t)
        v=peak.step(.15*a,.5) if case in ('cw','ssb','digital','residual') else .15*a
        loss=case=='common_loss' and t>=72
        m.adc[4]=0 if loss or case=='stuck_an4' else adc(v)
        r.frequency_khz=50500 if a>=.05 and not loss and case!='stuck_counter' else 0
        r.p.port[5]=0 if case in ('ptt1','overlap') and t<155 else 4096
        r.p.port[3]=0 if case=='overlap' and 25<=t<135 else 16384
        if case in ('cat','preselect') and t==20:r.p.rx[1].extend(response('ICOM',14060))
    begin=end=trip=0
    mask=relay=grant=unsafe=cat=0
    for j in range(400):
        r.advance(1,stimulus=feed)
        phase=r.get(130)
        mask|=r.get(37)
        cat=max(cat,r.get(35))
        if phase==1 and not begin:begin=j+1
        if begin and not phase and not end:end=j+1
        if m.c.get(0x108) and not trip:trip=j+1
        grant|=phase in (3,4)
        relay|=r.contacts()
        unsafe|=int(not m.lines[5]&2 or m.c.get(0x118)!=0)
    assert saved==bytes(m.ee) and not unsafe and not relay and not grant,(i,case,relay,unsafe,grant)
    if pickup and case!='preselect':assert not writes,(i,case,writes[:2])
    if case=='preselect':assert cat==14060 and writes and not trip,(i,cat,len(writes),trip)
    return [i,case,mask,cat,begin/2,end/2,trip/2,r.get(130),m.c.get(0x108),len(writes),relay,int(grant),unsafe,m.adc[4]]

if __name__=='__main__':
    pickup='--reference' not in sys.argv
    if pickup:CASES.append('preselect')
    with ProcessPoolExecutor(10) as pool,(OUT/('pickup.csv' if pickup else 'no-ack.csv')).open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('id case ptt cat_khz request_ms cancel_ms fault_ms final_phase fault writes contacts grant unsafe final_an4'.split())
        for row in pool.map(trial,[(i,c,pickup) for i in range(37) for c in CASES]):
            w.writerow(row)
            f.flush()
