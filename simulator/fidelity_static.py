"""Supplement traces with conservative direct SFR references in catalogued code."""
import os
import argparse
import struct
from collections import defaultdict
from pathlib import Path

from fidelity_report import ROOT, NAMES, observations, save
from fidelity_run import resolve
from flash import load, stock_catalog

MEM = {32:('R',1),33:('R',2),35:('R',4),36:('R',1),37:('R',2),
       40:('W',1),41:('W',2),43:('W',4)}


def direct(image, end):
    # Only follow a LUI within a short, straight-line window. Drop all
    # uncertain register definitions. This cannot resolve indexed pointers.
    words = struct.unpack_from('<%dI' % (end//4),image)
    for pos,w in enumerate(words):
        if w>>26 != 15 or (w & 0xfff0) not in (0xbf80,0x9f80,0x1f80):
            continue
        reg = w>>16 & 31
        if not reg:
            continue
        base = (w & 15)<<16
        for pc in range(pos+1,min(len(words),pos+9)):
            v = words[pc]
            op,rs,rt = v>>26,(v>>21)&31,(v>>16)&31
            imm = (v&65535) - ((v&32768)<<1)
            if op in MEM:
                access,size = MEM[op]
                if reg==rs and 0<=base+imm<0x100000:
                    yield pc*4,base+imm,size,access
                if access=='R' and reg==rt:
                    break
            elif op in range(8,16):
                if rt==reg:
                    break
            elif op==0 and v&63 in (0,2,3,32,33,34,35,36,37,38,39,42,43):
                if (v>>11)&31==reg:
                    break
            else:
                break


def execution_copy(row,images):
    from rx28 import configured
    rig = configured((row['id'],row['name'],*images),cat=True,tuner=True)
    for cpu,(chip,buf,meta) in enumerate(zip((rig.m,rig.p),images,row['images']),1):
        shadow = bytes(chip.u.mem_read(0x1d000000,len(buf)))
        changes = defaultdict(list)
        for k in range(0,len(buf),4):
            word = shadow[k:k+4]
            if word == buf[k:k+4]:
                continue
            if k==meta['irq']+4:
                why = 'IRQ_delay'
            elif cpu==1 and k==meta['lat'][0]:
                why = 'LATG_delay'
            elif cpu==1 and k in meta.get('pen', (0x2f60,0x2fe0) if row['id']==24 else ()):
                why = 'I2C_delay'
            elif word == bytes([0x21,0,0,0]):
                why = 'CP0_hook'
            else:
                why = 'unexplained'
            changes[why].append(hex(k))
        for reason,offsets in sorted(changes.items()):
            yield [row['id'],cpu,reason,len(offsets),' '.join(offsets)]


def scan(traces,roots):
    os.environ['SPE_FAST'] = 'python'
    dependencies = []
    for row in stock_catalog():
        i = row['id']
        seen = {(int(r['cpu']),int(r['offset'],16),int(r['size']),r['op'])
                for r in observations(traces,i,'')}
        images = load(resolve(row,roots))
        dependencies.extend(execution_copy(row,images))
        for cpu,buf in enumerate(images,1):
            refs = defaultdict(list)
            for pc,k,size,op in direct(buf,row['images'][cpu-1]['end']):
                refs[k,size,op].append(hex(pc))
            for (k,size,op),sites in sorted(refs.items()):
                yield [i,cpu,hex(k),NAMES.get(k&~15,'?'),size,op,
                       int((cpu,k,size,op) in seen),' '.join(sites)]


    save(traces/'host.csv','id cpu reason count offsets',dependencies)


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('traces',type=Path)
    p.add_argument('--library',action='append',type=Path,default=[])
    args = p.parse_args()
    save(args.traces/'direct.csv','id cpu offset register size op seen sites',
         scan(args.traces,[ROOT/'firmware',*args.library]))
