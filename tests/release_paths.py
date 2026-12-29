from stock_release import Pair,catalog,Cs,CS_ARCH_MIPS,CS_MODE_MIPS32,sys,csv,Path
from pa_supply import profiles
def inspect(folder,rows):
 for x in catalog():
    n=x['name']
    item={(v['mode'],v['ptt']):v for v in rows if v['name']==n}
    s,o=item['standby','1'],item['operate','1']
    a=Pair().install(next(Path(folder).rglob(n)).read_bytes())[0]
    gp=int.from_bytes(a[0x102c:0x102e],'little')
    data=profiles()[x['images'][0]['sha']]
    k=int(s['site'],16)
    branch=''
    addr=''
    if k and not s['wire']:
        # Last taken forward BNE skipping this sender in standby.
        for pc in (int(v,16) for v in s['pcs'].split()):
            ins=next(Cs(CS_ARCH_MIPS,CS_MODE_MIPS32).disasm(a[pc:pc+4],pc))
            if ins.mnemonic=='bne' and int(ins.op_str.split()[-1],16)>k:
                branch=hex(pc)
                for j in range(pc-4,pc-20,-4):
                    op=int.from_bytes(a[j:j+4],'little')
                    if op&0xffe00000==0x93800000:
                        addr=hex((gp+op)&65535)
                        break
    if k:
        assert a[k:k+4]==(0xf400000+0x1970//4).to_bytes(4,'little')
        assert o['caller']==hex(k)
        assert bytes.fromhex('00c0043c') in a[k-16:k+8]
    latch=int(addr,16) if addr else data['tx'] if s['wire'] else data['op']+2
    stores=[]
    for j in range(0,len(a)-4,4):
        op=int.from_bytes(a[j:j+4],'little')
        if op&0xffe0ffff!=0xa3800000|((latch-gp)&65535) or not op&0x1f0000:continue
        for u in range(j-4,j-24,-4):
            if int.from_bytes(a[u:u+4],'little')&0xffe0ffff==0x93800000|((data['op']-gp)&65535):
                stores.append(hex(j))
                break
    yield [n,hex(k) if k else '',hex(data['op']),hex(data['tx']),branch,addr,
           s['enqueue'],s['wire'],item['standby','2']['wire'],o['enqueue'],o['wire'],s['mask'],o['mask'],' '.join(stores)]
if __name__=='__main__':
    folder=Path(__file__).resolve().parents[1]/'evidence'
    with (folder/'release-timer.csv').open() as src,(folder/'release-paths.csv').open('w',newline='') as out:
        w=csv.writer(out,lineterminator='\n')
        w.writerow("name call operate_ram tx_ram standby_branch guard_ram standby_enqueue standby_wire handoff_wire operate_enqueue operate_wire standby_mask operate_mask nearby_operate_stores".split())
        w.writerows(inspect(sys.argv[1],list(csv.DictReader(src))))
