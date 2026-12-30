"""Offline classification of observed MMIO. No percentage denotes physical accuracy."""
import argparse
import csv
import io
import sys
from collections import Counter, defaultdict
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from board_profiles import MODELS, FAMILIES, identify
from fidelity_run import ROOT, save
from flash import stock_catalog, catalog

sys.path.append(str(ROOT / "c-lab"))
from init_matrix import REG

NAMES = dict(REG)
for off in (0, 0x200):
    n = 1 + (off >> 9)
    for k, label in [(0x5050,'I2C%dTRN'),(0x5060,'I2C%dRCV'),(0x5820,'SPI%dBUF'),
                     (0x6020,'U%dTXREG'), (0x6030,'U%dRXREG')]:
        NAMES[k+off] = label % n
for i in range(7):
    NAMES[0x86010+64*i] = 'PORT' + chr(65+i)
    NAMES[0x86020+64*i] = 'LAT' + chr(65+i)
NAMES.update({0x2810:'IC5BUF',0xf400:'NVMCON',0xf410:'NVMKEY',
              0xf420:'NVMADDR',0xf430:'NVMDATA',0xf610:'RSWRST'})
NAMES.update({0x7020:'PMADDR',0x7040:'PMDIN',0x9070:'ADC1BUF0',
              0x81030:'IFS0',0x81040:'IFS1',0x81050:'IFS2'})
PRIMARY = ('boot','status','cat','setup','display','operate','ptt','fault','held','release')


SECONDARY = ('reboot','uart','captures','band')
PHASES = PRIMARY + SECONDARY


def observations(folder,i,suffix):
    rows = read(folder/f'{i}{suffix}.csv')
    extra = read(folder/'supplement'/f'{i}{suffix}.csv')
    for r in extra:
        if r['phase']=='boot':
            r['phase']='reboot'
    return rows+extra


def classify(cpu,k,size,op):
    """Return a conservative review label for the reference Python rig only."""
    base = k & ~15
    n = NAMES.get(base)
    if not n or size not in (1,2,4) or k % size or op not in ('R','W'):
        return 'unknown'
    if n in ('RSWRST','NVMCON','NVMKEY','NVMADDR','NVMDATA'):
        return 'unsupported'
    if op == 'R':
        if k in (0x7010,0x7040):
            return 'fixed-ready'
        if k in (0x5000,0x5200,0x5a10,0x6010,0x6210,0x9000,0x9070):
            return 'simplified'
        if k in (0x5060,0x5260,0x5a20,0x6030,0x6230,0x81030,0x81040):
            return 'device'
        if n.startswith('PORT') and k == base:
            return 'fixture'
        return 'readback'
    if k in (0x5050,0x5250,0x5a20,0x6020,0x6220,0x7020,0x7040):
        return 'device'
    if k==0x5820 and cpu==1:
        return 'simplified'
    if n.startswith(('LAT','PORT')) and k%4==0:
        return 'output'
    if n.startswith(('IFS','IPC','IEC')) or k in (0x9004,0x9008,0x5008,0x5208,0x9040):
        return 'simplified'
    return 'configuration'


def read(p):
    with p.open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))


def require(ok, context):
    if not ok:
        raise ValueError(context)


def replacement(folder,out):
    ids = {str(a['id']):a['name'] for a in catalog()}
    tables = {}
    for stem,keys in [('private',['mode','cpu']),('parity',['stage']),
                      ('cat',[]),('menu',[]),('analog',[])]:
        data = read(folder/(stem+'.csv'))
        table = {(r['id'],*(r[k] for k in keys)):r for r in data}
        factor = {'private':4,'parity':3}.get(stem,1)
        require(len(data)==len(table)==len(ids)*factor,stem)
        require(all(r['id'] in ids and r.get('name',ids[r['id']])==ids[r['id']] for r in data),stem)
        tables[stem] = table
    rows = []
    for i,name in ids.items():
        counts = [sum(int(tables['private'][i,m,c][field]) for c in ('1','2'))
                  for m in ('WATCH','AUTO') for field in ('reads','writes')]
        same = all(not tables['parity'][i,s]['differences'] for s in ('boot','band','input'))
        cat,menu,analog = (tables[s][i,] for s in ('cat','menu','analog'))
        radios = (cat['cat1_khz'],cat['cat2_khz'])==('7100','14050')
        stored = (menu['commits'],menu['contacts_open'],menu['recovered'])==('3','1','2')
        load = analog['fault']==analog['overlap']=='0' and analog['saves']=='1'
        rows.append([i,name,*counts,int(same),int(radios),int(stored),int(load)])
    save(out/'replacement.csv','id name watch_reads watch_writes auto_reads auto_writes parity cat menu analog',rows)
    return rows


def checks(states):
    s = states
    return dict(boot=all('Standby' in s[p]['lcd'] for p in ('boot','reboot')),
                activity=all(all(int(t[k])>0 for k in ('irq1','irq2','spi')) for t in s.values()),
                lcd_reply=int(s['status']['txbytes'])-int(s['boot']['txbytes'])==371,
                cat='20m' in s['cat']['lcd'].replace(' ','') and '40m' in s['boot']['lcd'].replace(' ',''),
                setup='SETUP' in s['setup']['lcd'],
                display='Standby' in s['display']['lcd'],
                operate='PA OUT' in s['operate']['lcd'],
                keyed=s['ptt']['RF1']=='0' and s['ptt']['RA14']=='1',
                drive_low=s['fault']['RA14']==s['held']['RA14']=='0',
                rf1_high_500=s['fault']['RF1']=='1',
                rf1_high_1800=s['held']['RF1']=='1',
                released=s['release']['RF1']==s['release']['RA14']=='1')


def report(folder,auto,out):
    out.mkdir(exist_ok=True,parents=True)
    builds = stock_catalog()
    totals,summary,states,regs,details = Counter(),[],[],{},[]
    for row in builds:
        i,name = row['id'],row['name']
        s = observations(folder,i,'-states')
        require(tuple(r['phase'] for r in s)==PHASES and all(
            r['name']==name and int(r['id'])==i for r in s),name)
        states.extend(s)
        result = checks({r['phase']:r for r in s})
        by_cpu = defaultdict(set)
        counts = Counter()
        seen = set()
        for r in observations(folder,i,''):
            cpu,k,size,op,n = int(r['cpu']),int(r['offset'],16),int(r['size']),r['op'],int(r['hits'])
            phase = r['phase']
            key = cpu,k,size,op
            require((phase,key) not in seen and cpu in (1,2) and phase in PHASES and
                    int(r['id'])==i and n>0 and 0<=k<0x100000, (name,r))
            seen.add((phase,key))
            label = classify(cpu,k,size,op)
            counts[label]+=n
            by_cpu[cpu].add(k & ~15)
            record = regs.setdefault(key,[set(),set(),0])
            record[0].add(i)
            record[1].add(phase)
            record[2]+=n
            details.append([i,cpu,phase,hex(k),size,op,r['first_pc'],n,label])
        require({(phase,key[0]) for phase,key in seen} ==
                {(phase,cpu) for phase in PHASES for cpu in (1,2)},name)
        require(all(('uart',(cpu,k,4,'R')) in seen for cpu in (1,2)
                    for k in (0x6030,0x6230)),f'{name} missing UART receive evidence')
        totals.update(counts)
        model,path,_,rails,fan = identify(*(a['sha'] for a in row['images']),name)
        require(model==MODELS[name[-3:]] and path==FAMILIES[int(name[-1])].controller,name)
        summary.append([i,name,model,path,fan,len(by_cpu[1]),len(by_cpu[2]),sum(counts.values()),
                        counts['unknown']+counts['unsupported'],*(int(x) for x in result.values())])
    save(out/'stock.csv','id name model filter fans cpu1_registers cpu2_registers hits flagged '+' '.join(result),summary)
    save(out/'phases.csv',' '.join(states[0]),(s.values() for s in states))
    save(out/'access.csv','cpu offset register size op treatment builds hits phases ids',
         ([cpu,hex(k),NAMES.get(k&~15,'?'),size,op,classify(cpu,k,size,op),len(ids),n,
           ' '.join(p for p in PHASES if p in phases),' '.join(map(str,sorted(ids)))]
          for (cpu,k,size,op),(ids,phases,n) in sorted(regs.items())))
    buf = io.StringIO()
    w = csv.writer(buf,lineterminator='\n')
    w.writerow('id cpu phase offset size op first_pc hits treatment'.split())
    w.writerows(details)
    with ZipFile(out/'events.zip','w') as z:
        z.writestr(ZipInfo('events.csv'),buf.getvalue(),compress_type=ZIP_DEFLATED)
    matches = replacement(auto,out)
    direct = read(folder/'direct.csv')
    host = read(folder/'host.csv')
    direct_counts = Counter(r['register'] for r in direct if r['seen']=='0')
    host_counts = Counter()
    for r in host:
        host_counts[r['reason']] += int(r['count'])
    pairs = {(str(a['id']),str(cpu)) for a in builds for cpu in (1,2)}
    for rows in (direct,host):
        require({(r['id'],r['cpu']) for r in rows} == pairs,'missing application')
    unseen = [r for r in direct if r['seen']=='0']
    issues = [r for r in host if r['reason']=='unexplained']
    save(out/'unseen.csv',' '.join(direct[0]),(r.values() for r in unseen))
    save(out/'host.csv',' '.join(host[0]),(r.values() for r in host))
    revision = read(auto/'revision.csv')
    require(len(revision)==len({(r['id'],r['identity']) for r in revision})==99,'revision')
    limits = [(r['id'],r['identity']) for r in revision if r['original_limit']!=r['compiled_limit']]
    with ZipFile(out/'inputs.zip','w') as z:
        for name,source in [('direct.csv',folder),*((f,auto) for f in
              ('revision.csv','private.csv','parity.csv','analog.csv','menu.csv','cat.csv','guests.sha256'))]:
            z.writestr(ZipInfo(name),(source/name).read_bytes(),compress_type=ZIP_DEFLATED)

    failures = [r[0] for r in matches if any(r[4:6]) or not all(r[6:])]
    stats = [(key,sum(r[j] for r in summary), ' '.join(str(r[0]) for r in summary if not r[j]))
             for j,key in enumerate(result,9)]
    labels = Counter(classify(*k) for k in regs)
    report_text = ['# Simulator fidelity results','',
        'Offline Python reference backend. Each row in [stock](stock.csv) is one package label. '
        'The [phase log](phases.csv) records endpoint observations. '
        'See the [method and limitations](../FIDELITY.md) before interpreting these results.','',
        f'{len(summary)} stock pairs, {len(states)} phase snapshots and {sum(totals.values()):,} guest peripheral accesses. '
        f'{len(regs)} distinct processor, offset, width and direction combinations.','',
        '| Treatment | Combinations | Accesses |','|---|---:|---:|',
        *[f'| {k} | {labels[k]} | {n:,} |' for k,n in sorted(totals.items())],
        '', 'Inspect [all combinations](access.csv) or [the per-phase counts and first PCs](events.zip).','',
        f'The direct-reference scan found {len(direct):,} per-application access combinations. '
        f'[Unobserved in these phases](unseen.csv): {len(unseen)}. '
        f'[Execution-copy substitutions](host.csv) with no explanation: {len(issues)} groups. '
        'The [source tables](inputs.zip) include direct references and AUTO qualification inputs.','',
        '| Direct reference outside these traces | Combinations |','|---|---:|',
        *[f'| {k} | {v} |' for k,v in direct_counts.most_common()],
        '', '| Execution-copy hook | Instruction sites |','|---|---:|',
        *[f'| {k} | {v} |' for k,v in host_counts.most_common()],
        '', '| Observation | Matched | Other IDs |','|---|---:|---|',
        *[f'| {k} | {n}/{len(summary)} | {missing or "-"} |' for k,n,missing in stats],
        '',f'[Replacement checks](replacement.csv) matched on {len(matches)-len(failures)}/{len(matches)} AUTO profiles. '
        f'Profiles without AUTO coverage include ID {", ".join(str(r[0]) for r in summary if str(r[0]) not in {a[0] for a in matches}) or "none"}.',
        '',f'Hardware identity fixtures compared: {len(revision)}. ATU admission differences: {len(limits)}. '
        'See revision.csv in the source tables.', '',
        '| Profile | Identity | Stock limit | AUTO limit |','|---|---|---|---|',
        *[f"| {r['id']} | {r['identity']} | {r['original_limit']} | {r['compiled_limit']} |"
          for r in revision if r['original_limit']!=r['compiled_limit']],
        '', 'No physical hardware was tested. An unobserved register is outside this run. A classified access is not a guarantee of accuracy.','']
    (out/'README.md').write_bytes('\n'.join(report_text).encode())
    print('\n'.join(report_text))
    mandatory = all(n==len(builds) for key,n,_ in stats if key!='rf1_high_500')
    return (mandatory and totals['unknown']==totals['unsupported']==0 and not failures and not issues
            and limits==[('5','23')] and all(r['mode']=='1' for r in revision))


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('traces',type=Path)
    parser.add_argument('auto',type=Path)
    parser.add_argument('out',type=Path)
    args = parser.parse_args()
    if not report(args.traces,args.auto,args.out):
        raise SystemExit('Review unclassified accesses or failed AUTO checks')
