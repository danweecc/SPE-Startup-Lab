"""Inspect AUTO SPI supply readings every simulated 500 us through fault onset."""
from web_carrier import Lab,main,key

def trial(path,drive,variable=False,ramp=False):
    lab=Lab()
    lab.command(dict(op='experimental',profile=path.name))
    lab.handle(dict(op='restart'),None,0,'')
    lab.running=False
    r=lab.r
    lab.command(dict(op='thermal',variable=variable,ramp=ramp,two=False,ambient=23,airflow=1))
    g=r.g
    lab.advance(1000)
    level=1 if path.suffix=='.pk5' else 2
    for _ in range(3):
        if g.get(118)==level:break
        key(lab,11)
    key(lab,13)
    lab.advance(1200)
    assert g.get(960)==level+1
    lab.command(dict(op='signal',khz=7140,watts=drive,port=1,ant=1,r=50,x=0,enabled=True,ptt=True,sequence=True))
    peak=raw=volts=amps=0
    for step in range(1000):
        lab.advance(.5)
        peak=max(peak,r.plant.forward)
        amps=max(amps,r.board.amps)
        raw=max(raw,r.p.adc[2])
        volts=max(volts,g.get(33))
        current=g.get(34)
        fault=r.m.report()['fault']
        if fault:break
    centered=g.family in (4,5)
    high=current in (0,1023) if centered else current>=600
    assert volts<=550 and g.get(968) and peak>drive
    assert high==bool(fault) and fault in (0,2),(path.name,current,fault)
    if ramp:
        assert not fault and not r.p.report()['fault'] and peak>drive*5
    return dict(actual_drive=round(r.board.front.actual,2),build=path.name,drive=drive,elapsed_ms=(step+1)/2,peak_W=round(peak,2),
                peak_A=round(amps,3),max_decivolts=volts,peak_AN2=raw,spi_current=current,
                centered=int(centered),cpu1_fault=fault,cpu2_fault=r.p.report()['fault'])

def check(path,mode):
    return [trial(path,w,mode in ('curve','ramped'),mode=='ramped') for w in (2,15 if path.suffix=='.pk2' else 60)]

if __name__=='__main__':main(check)
