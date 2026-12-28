"""Sample both SWR timer gate operands under independent ADC steps."""
import csv
import struct
import sys
from pathlib import Path

from continuous import UC_MIPS_REG_GP
from core_matrix import jobs
from fw import dis
from rx28 import configured


def run(task):
    job, call = task
    code = job[2]
    d = dis(code)
    assert d[call] == 'jal 0xd001818'
    store = call - 28
    assert d[store].startswith('sh ') and '($gp)' in d[store]
    r = configured(job,cat=True,tuner=True)
    r.board.schematic = True
    r.io.set(4,True)
    with r.cores(False):
        r.advance(3300)
        r.press(13)
        r.advance(4200)
        r.setptt(1)
        r.m.adc[:5] = [180,8,180,8,100]
        r.advance(4710)
    base = r.m.u.reg_read(UC_MIPS_REG_GP)
    addrs = [(base+struct.unpack_from('<h',code,store-k)[0]) & 65535 for k in (32,20)]
    assert all(d[store-k].startswith("lhu ") for k in (32,20))
    rows = []
    for a,b in [(180,8),(180,160),(180,40),(90,40),(90,8),(220,8)]:
        r.m.adc[:2] = [a,b]
        with r.cores(False):
            r.advance(r.time+350)
        vals = [int.from_bytes(r.m.u.mem_read(i,2),"little") for i in addrs]
        rows.append([job[1],a,b,*map(hex,addrs),*vals])
    return rows


if __name__ == '__main__':
    with open(sys.argv[2],'w',newline='') as f:
        w = csv.writer(f,lineterminator="\n")
        w.writerow("build AN0 AN1 addr51 addr101 field51 field101".split())
        for j in jobs(Path(sys.argv[1])):
            if j[1] in ("31_07_18_C_15s.pk2","14_10_15_A_15s.pk2"):
                w.writerows(run((j,0x2f18 if j[1].startswith("31") else 0x2e98)))
