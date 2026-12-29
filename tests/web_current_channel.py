"""Force only the virtual CPU2 ADC input. Observe stock CPU1 LCD."""
import re
from web_carrier import boot,key,signal,screen,main
from pa_supply import profiles


def test(path,mode):
    lab=boot(path)
    r=lab.r
    q=r.plant
    info=profiles()[r.m.spec["sha"]]
    key(lab,13)
    lab.advance(1200)
    signal(lab,2)
    lab.advance(500)
    update=q.update
    def inject(board):
        update(board)
        r.p.adc[2]=code
    q.update=inject
    rows=[]
    for delta in [100,300,400]:
        code=delta+(512 if info["taurus"] else 0)
        lab.advance(1400)
        lcd=screen(r.m)
        m=re.search(r'I PA.*?([0-9]+[.][0-9]+) A',lcd)
        assert m,(path.name,code,lcd)
        rows.append(dict(build=path.name,code=code,nominal_gain=info["gain"],
                         raw_dA=(delta*8695 if info["taurus"] else delta*8064+5000)//10000,
                         lcd_A=m[1] if m else "",lcd=lcd))
    return rows

if __name__=="__main__":
    main(test)
