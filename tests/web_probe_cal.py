"""Offline web fixture regression for the calibrated and earlier AUTO bundles."""
from web_bundle import Lab, BUNDLED
from web_builds import PREVIOUS, LEGACY


def check(version, profile, expected):
    lab=Lab()
    def send(op,**kw):
        return lab.handle(dict(op=op,**kw),None,0,"")
    for side,variant in [(1,"1graphic"),(2,"2auto")]:
        send("stage",side=side,variant=variant,version=version)
    send("program",profile=profile)
    lab.running=False
    r=lab.r
    assert r.probe.stock_bridge==(version!=LEGACY)
    assert not r.probe.normalize_bridge
    lab.advance(800)
    send("sweep",example="EFHW",ant=1)
    send("signal",enabled=False,ptt=False,ant=1,port=1,khz=7140,watts=5,sweep=True)
    send("key",key=9)
    for _ in range(400):
        lab.advance(.5)
        if r.probe.on:
            break
    assert r.probe.on and r.m.adc[0]==expected,(profile,r.m.adc)
    print(profile,version,"first raw ADC",r.m.adc[:4],flush=True)
    for _ in range(40):
        lab.advance(100)
        if (not r.g.get(109) and r.g.get(132)) or r.m.report()['fault']:break
    assert not r.g.get(109) and r.g.get(132) and not r.m.report()["fault"]
    assert not r.probe.overlap and r.trace["best"][4]<1.5


if __name__=="__main__":
    check(LEGACY,"08_06_26_A_V3.pk2",112)
    check(PREVIOUS,"08_06_26_A_V3.pk2",52)
    check(BUNDLED,"08_06_26_A_V3.pk2",52)
    check(BUNDLED,"17_05_11_A.pk1",39)
    check(BUNDLED,"29_04_25_A_T.pk4",52)
