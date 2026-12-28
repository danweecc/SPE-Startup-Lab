"""Matched peripheral and user-visible checks for strict WATCH and AUTO."""
import csv
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from autonomous import Pair
from auto_board import board
from unified import Unified,new_workspace
from settings import transaction
from lab import IO
from unicorn import UC_HOOK_MEM_READ,UC_HOOK_MEM_WRITE,UC_MEM_READ


def observe(c):
    reads,writes=set(),set()
    def record(u,op,address,size,value,data):
        (reads if op==UC_MEM_READ else writes).add((address-IO-0x70000)//4)
    c.u.hook_add(UC_HOOK_MEM_READ|UC_HOOK_MEM_WRITE,record,begin=IO+0x70000,end=IO+0x70fff)
    return reads,writes


def snapshot(pair):
    m=pair.m.report()
    return tuple(pair.get(k) for k in (1,38,39,40,41,56,60,110))+(
        m['band'],m['antenna'],m['l'],m['c'],pair.m.i2c.word(33),
        pair.m.lines[5]&2,pair.p.lines[1]&49152,m['fault'],pair.p.report()['fault'])


FIELDS='khz config_ready cat1 cat2 input issues route state band antenna l c latch rf1 inhibit fault1 fault2'.split()


def trial(i):
    b=board(i)
    with TemporaryDirectory() as d:
        path=Path(d)/'workspace'
        new_workspace(path,i)
        expected=transaction(path)[2]
        w=Unified(path,False,strict=True,framed_spi=True)
        with patch('settings.guest',side_effect=AssertionError('WATCH required')):
            r=Pair(i,cold=True,seeds=(111,222))
        if expected!=r.base: raise AssertionError((i,'initial EEPROM'))
        logs=[observe(c) for c in (w.m,w.p,r.m,r.p)]
        rows=[]
        for stage,khz in [('boot',7100),('band',14050),('input',14050)]:
            w.frequency(khz)
            r.frequency_khz=khz
            if stage=='input':
                w.panel_press(1)
                r.m.panel_contacts=[(0,0)]
                r.advance(28)
                r.m.panel_contacts=()
            w.advance(160)
            r.advance(320)
            a,both=snapshot(w),snapshot(r)
            diff=' '.join(k for k,x,y in zip(FIELDS,a,both) if x!=y)
            rows.append([i,b.name,stage,diff,*a,*both])
        if any(x or y for x,y in logs[2:]) or bytes(r.m.ee)!=expected:
            raise AssertionError((i,'AUTO private access or write'))
        return rows,[[i,b.name,kind,side,len(rd),len(wr),' '.join(map(str,sorted(rd))),' '.join(map(str,sorted(wr)))]
                     for (kind,side),(rd,wr) in zip([('WATCH',1),('WATCH',2),('AUTO',1),('AUTO',2)],logs)]


def cat(i):
    from radio_frames import frame
    r=Pair(i,cold=True)
    r.frequency_khz=0
    r.advance(350)
    for port,f in [(1,7100),(0,14050)]:
        r.p.rx[port].extend(frame(dict(radio="ICOM",model_code=""),f))
    r.advance(250)
    one=r.m.report()['band']
    r.key(1)
    r.advance(220)
    two=r.m.report()['band']
    assert (r.get(35),r.get(36),one,two)==(7100,14050,4,6),(i,one,two)
    assert r.get(41)==1 and not r.m.changes and not r.contacts() and not r.m.report()['fault']
    return [i,r.get(35),r.get(36),one,two]


def revision(args):
    i,identity,original,replacement=args
    profile=board(i)
    data=profile.fixture(identity)
    r=Pair(i,journal=True,restart=data,cold=True)
    r.advance(350)
    assert r.get(38) and r.get(943) and r.get(110)==1 and not r.m.report()['fault'],args
    assert not r.contacts() and bytes(r.m.ee)==data and not r.m.changes
    return [i,identity,original,replacement,int(identity==profile.stock_default),r.get(110)]


def revisions(out,pool,ids):
    tasks=[(i,*row) for i in ids for row in board(i).revisions]
    with (out/'revision.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('id identity original_limit compiled_limit stock_default mode'.split())
        for row in pool.map(revision,tasks):
            w.writerow(row)
            f.flush()


def symbol_audit(out):
    from build import ELFFile,image_file
    def functions(label):
        with image_file(label).open("rb") as f:
            table=ELFFile(f).get_section_by_name(".symtab")
            return {s.name:s["st_size"] for s in table.iter_symbols()
                    if s["st_info"]["type"]=="STT_FUNC"}
    with (out/"functions.csv").open("w",newline="") as f:
        w=csv.writer(f,lineterminator="\n")
        w.writerow("cpu symbol watch_bytes auto_bytes".split())
        for cpu,label in ((1,"1watch"),(2,"2strictwatch")):
            a,b=functions(label),functions(str(cpu)+"auto")
            for key in sorted(a.keys()|b.keys()):
                w.writerow([cpu,key,a.get(key,''),b.get(key,'')])


def audit(out,pool,ids):
    symbol_audit(out)
    with (out/'profiles.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(asdict(board(0)))
        for i in ids:
            w.writerow([';'.join(map(str,x)) if isinstance(x,tuple) else x for x in asdict(board(i)).values()])
    with (out/'parity.csv').open('w',newline='') as f,(out/'private.csv').open('w',newline='') as g:
        w,v=(csv.writer(h,lineterminator='\n') for h in (f,g))
        w.writerow(['id','name','stage','differences']+[m+'_'+k for m in ('watch','auto') for k in FIELDS])
        v.writerow('id name mode cpu reads writes read_slots write_slots'.split())
        for rows,logs in pool.map(trial,ids):
            w.writerows(rows)
            v.writerows(logs)
            f.flush()
            g.flush()


if __name__=='__main__':
    import sys
    from concurrent.futures import ProcessPoolExecutor
    out=Path(sys.argv[1])
    out.mkdir(exist_ok=True)
    with ProcessPoolExecutor(6) as pool:
        audit(out,pool,range(37))
