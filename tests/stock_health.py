"""Inspect the stock type 07 builder and measure fan counters directly."""
from stock_release import *
def measure(task):
    x,lib=task
    n=x['name']
    a,b=Pair().install(next(Path(lib).rglob(n)).read_bytes())
    k=next(int(r['call'],16) for r in csv.DictReader((root/'hardware/rf-study/queue2.csv').open()) if r['build']==n and r['tags']=='0x7')
    asm=list(Cs(CS_ARCH_MIPS,CS_MODE_MIPS32).disasm(b[k-128:k],k-128))
    regs=[int(t.op_str.split(', ')[1].split('(')[0],0) for t in asm if t.mnemonic=='lhu' and '$gp' in t.op_str]
    masks=[int(t.op_str.split(', ')[-1],0) for t in asm if t.mnemonic=='ori']
    assert len(set(regs))==4 and masks==[1,2,4,8,16] and '0x1c00' in asm[2].op_str,(n,masks,regs)
    r=configured((x['id'],n,a,b),tuner=True)
    p=r.p
    r.advance(2000)
    gp=p.u.reg_read(UC_MIPS_REG_GP)&65535
    addrs=[gp+i for i in dict.fromkeys(regs)]
    r.trace.clear()
    peak=[0]*4
    end=[0]*4
    for j in range(3000):
        if j<=200 and j%20==0:
            for bit in (5,9,13,17):p.flag(0x81030,1<<bit)
        if j==500:p.port[6]=p.port.get(6,0)|32768
        r.step()
        for s,addr in enumerate(addrs):
            value=int.from_bytes(p.u.mem_read(addr,2),'little')
            peak[s]=max(peak[s],value)
            if value:end[s]=(j-200)/2
    words=[t[3]&0x3ffffff for t in r.trace if t[3]>>26==7]
    hot=[0]*4
    if 'CAT NONE' in ' '.join(r.m.screen()):r.advance(9000)
    r.press(13)
    r.advance(r.time+850)
    r.m.adc[5]=210
    for j in range(5200):
        if j%20==0:
            for bit in (5,9,13,17):p.flag(0x81030,1<<bit)
        r.step()
        for ch,addr in enumerate(addrs):
            val=int.from_bytes(p.u.mem_read(addr,2),'little')
            hot[ch]=max(hot[ch],val)
    return [n,hex(k),' '.join(map(hex,addrs)),*peak,*end,' '.join(str(w) for i,w in enumerate(words) if not i or words[i-1]!=w),*hot]
if __name__=='__main__':
    with ProcessPoolExecutor(7) as pool,open(sys.argv[2],'w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow("name call counters peak1 peak2 peak3 peak4 last1_ms last2_ms last3_ms last4_ms payloads hot1 hot2 hot3 hot4".split())
        for row in pool.map(measure,[(x,sys.argv[1]) for x in catalog()]):
            w.writerow(row)
            f.flush()
