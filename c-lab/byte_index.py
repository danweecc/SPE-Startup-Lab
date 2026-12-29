"""Review index of byte stores, including indirect stores without assigned semantics."""
from collections import defaultdict
from struct import unpack
from destination_evidence import rows, OUT, csv
from stock_pickup import jobs, Path, sys
from rx28 import configured

def scan(job,side,image):
    words=unpack('<%dI'%(len(image)//4),image)
    allsites=defaultdict(list)
    for i,w in enumerate(words):
        if w>>26!=40:continue
        src=w>>16&31
        reg=w>>21&31
        offset=(w&65535)-65536*bool(w&32768)
        literal=''
        if not src:literal=0
        elif i and words[i-1]>>16 in (0x2400+src,0x3400+src):
            literal=words[i-1]&255
        allsites[reg,offset].append(f'{i*4:x}'+('' if literal=='' else f'={literal}'))
    for (reg,off),items in sorted(allsites.items()):
        yield [job[1],side,reg,off,' '.join(items)]

if __name__=='__main__':
    with (OUT/'byte-index.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('build cpu base_register offset stores'.split())
        for job in jobs(Path(sys.argv[1])):
            r=configured(job,cat=False,tuner=True)
            for side,image in enumerate(r.images,1):
                w.writerows(scan(job,side,image))
