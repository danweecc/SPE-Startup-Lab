"""Stock SET > DISPLAY on a synthetic web board."""
from concurrent.futures import ProcessPoolExecutor
from web_standby import Lab, ROOT, local_packages

def check(path):
    lab=Lab()
    lab.install(path.read_bytes(),path.name)
    lab.running=False
    m=lab.r.m
    lab.advance(10500)
    def key(k):
        lab.command(dict(op='key',key=k))
        lab.advance(400)
    key(17)
    for _ in range(7):
        if 'CONTRAST' in ' '.join(m.screen()):break
        key(16)
    key(17)
    assert 'CONTRAST' in ' '.join(m.screen()),path.name
    initial=bytes(m.ee[0x7fff:0x8001])
    assert initial[0]==16 and initial[1] in (108,113),(path.name,initial)
    def bars():
        return tuple(bytes(m.lcd[i:i+17]) for i in (3295,3375))
    original=bars()
    key(5)
    first=bars()
    assert m.ee[0x7fff]==15 and lab.snapshot()["backlight"]==15,path.name
    assert first[0]!=original[0] and first[1]==original[1],path.name
    key(7)
    assert m.ee[0x8000]==initial[1]-1 and lab.snapshot()["backlight"]==15,path.name
    assert bars()[0]==first[0],path.name
    for _ in range(3):key(7)
    assert bars()[1]!=first[1],path.name
    key(6)
    key(8)
    assert list(m.ee[0x7fff:0x8001])==[16,initial[1]-3],path.name
    key(1)
    assert bytes(m.ee[0x7fff:0x8001])==initial and bars()==original,path.name
    return initial[1]

if __name__=="__main__":
    from collections import Counter
    with ProcessPoolExecutor(5) as pool:
        values=Counter(pool.map(check,local_packages(ROOT/"firmware").values()))
    print("Display settings passed",values)
