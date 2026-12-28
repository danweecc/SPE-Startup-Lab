"""Compare actual linked RAM for like-for-like AUTO Full ELF files."""
import csv,sys
from build import ELFFile
from pathlib import Path


def layout(filename):
    with Path(filename).open('rb') as f:
        elf=ELFFile(f)
        return {s.name:(s['sh_addr']-0xa0000000,s.data_size)
                for s in elf.iter_sections() if s['sh_flags']&2 and
                0xa0000000<=s['sh_addr']<0xa0008000 and s.data_size}


def report(before,after,path):
    a,b=layout(before),layout(after)
    assert a.keys()==b.keys()
    with open(path,'w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('section address before after saved'.split())
        for name,(address,used) in sorted(b.items(),key=lambda x:x[1]):
            assert a[name][0]==address
            w.writerow([name,hex(address),a[name][1],used,a[name][1]-used])
    print('Total saved',sum(x[1] for x in a.values())-sum(x[1] for x in b.values()))
    print('Space before panel',0x3000-sum(b['.bss']))


if __name__=='__main__':report(*sys.argv[1:])
