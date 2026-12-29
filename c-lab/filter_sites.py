"""Decode identified CPU1 store sites and check the timer signature against replay."""
from filter_layout import layout
from rx28 import configured
from stock_pickup import csv,OUT,jobs,sys,Path

def trace(job,events):
    name=job[1]
    events=[x for x in events if x['build']==name and x['delay_us']=='100']
    bandpc,req,clears=layout(job)
    m=configured(job,cat=False,tuner=True).m
    def word(pc):
        return int.from_bytes(m.u.mem_read(0x1d000000+pc,4),'little')
    bands=[x for x in events if x['pc']==hex(bandpc)]
    assert [x['after'] for x in bands]==['4','1']
    assert word(bandpc)>>26==40
    result=dict(build=name,band_pc=hex(bandpc),band_ram=bands[0]['addr'],
                first_us=bands[0]['us'],second_us=bands[1]['us'],filter=bands[1]['filter'],
                request_pc='',request_ram='',clear_pc='',clear_us='',second_prior='',
                busy_branch='',timer_pc='',ticks='',dispatch_pc='')
    writes=[x for x in events if x['pc']==hex(req or 0) and x['after']=='2']
    resets=[x for x in events if int(x['pc'],16) in clears and x['after']=='0']
    if len(writes)!=2 or not resets:return result
    clear=int(resets[0]['pc'],16)
    assert writes[0]['addr']==resets[0]['addr']
    result.update(request_pc=hex(req),request_ram=writes[0]['addr'],clear_pc=hex(clear),
                  clear_us=resets[0]['us'],second_prior=writes[1]['before'])
    for pc in range(clear-400,clear,4):
        if word(pc)>>21==9<<5 and word(pc)&65535 in (500,160):
            result.update(timer_pc=hex(pc),ticks=word(pc)&65535)
    if writes[1]['before']=='2':
        assert result['ticks']==500 and word(req-8)>>26==4
        busy,=[i for i in range(clear-400,clear-260,4) if word(i)>>26==5 and word(i)&65535==3 and word(i+8)>>21==0x51c]
        assert word(busy-4)&65535==word(clear+4)&65535
        dispatch,=[i for i in range(clear-240,clear,4) if word(i)>>26==3 and word(i+4)==0x24040003]
        assert word(clear)>>16==0xa380
        assert word(clear)&65535==word(req)&65535
        result.update(busy_branch=hex(busy),dispatch_pc=hex(dispatch))
    return result

if __name__=='__main__':
    with (OUT/'filter-access.csv').open() as f:events=list(csv.DictReader(f))
    data=[trace(job,events) for job in jobs(Path(sys.argv[1]))]
    with (OUT/'filter-sites.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=data[0],lineterminator='\n')
        w.writeheader()
        w.writerows(data)
