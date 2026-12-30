"""Check stock startup with different trims in synthetic EEPROM only."""
from current_trim import ROOT,jobs,csv
from rx28 import configured
from concurrent.futures import ProcessPoolExecutor


def trial(args):
    job,row=args
    rows=[]
    for offset,gain in [(-7,80),(9,120)]:
        r=configured(job,cat=True,tuner=True)
        m,p=r.m,r.p
        m.ee[0x80df:0x80e1]=bytes(2)
        m.ee[int(row["offset_cell"],16)]=offset&255
        m.ee[int(row["gain_cell"],16)]=gain
        assert job[1]==row["build"]
        centered=job[1].endswith((".pk4",".pk5"))
        m.adc[5]=p.adc[0]=p.adc[8]=75
        p.adc[1:3]=[480,512 if centered else 0]
        with r.cores(False):
            r.advance(3000)
            r.press(13)
            r.advance(3850)
            r.setptt(1)
            r.advance(4300)
            m.adc[:5]=[0,0,0,0,100]
            p.adc[2]=800 if centered else 250
            first=None
            for step in range(1,371):
                r.advance(4300+10*step)
                if first is None and m.lines.get(5,0)&2:
                    first=10*step
                if step==100:
                    def get(key,length=1):
                        return int.from_bytes(m.u.mem_read(int(row[key],16),length),"little",signed=key=="offset_ram")
                    raw=get("raw_ram",2)
                    actual=get("offset_ram"),get("gain_ram")
        rows.append(dict(build=job[1],offset=offset,gain=gain,loaded_offset=actual[0],
                         loaded_gain=actual[1],raw_dA=raw,first_rf1_ms=first))
    assert all((r["loaded_offset"],r["loaded_gain"])==(r["offset"],r["gain"]) for r in rows)
    assert rows[0]["first_rf1_ms"]==rows[1]["first_rf1_ms"]
    assert rows[0]["raw_dA"]==rows[1]["raw_dA"]==(250 if centered else 202)
    return rows


if __name__=="__main__":
    with (ROOT/"evidence/current-trim.csv").open() as f:
        pairs=list(zip(jobs(ROOT/"firmware"),csv.DictReader(f),strict=True))
    with ProcessPoolExecutor(8) as pool:
        results=[r for group in pool.map(trial,pairs) for r in group]
    with (ROOT/"evidence/current-boot.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,results[0])
        w.writeheader()
        w.writerows(results)
