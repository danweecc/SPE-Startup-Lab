"""Candidate GP-relative request stores. Validate using the observed write sequence."""
from stock_pickup import OUT, csv, jobs, Path, sys
from rx28 import configured
import struct
def layout(job):
    with (OUT/'destination-map.csv').open() as f:
        pc=int(next(x for x in csv.DictReader(f) if x['build']==job[1])['band_pc'],16)
    m=configured(job,cat=False,tuner=True).m
    words=struct.unpack('<32768I',m.u.mem_read(0x1d000000,131072))
    cand=[i for i in range(pc//4-95,pc//4) if words[i]>>21==0x51c and words[i-1]&65535==2]
    if not cand:return pc,None,[]
    j=cand[-1]
    refs=[i*4 for i,w in enumerate(words) if w&0xffe0ffff==words[j]&0xffe0ffff and not (w&0x1f0000)]
    return pc,j*4,refs
if __name__=='__main__':
    for job in jobs(Path(sys.argv[1])):
        print(job[1],*[hex(x) if isinstance(x,int) else x for x in layout(job)])
