"""Generate per-build monitor comparisons from measured application data."""
import csv
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'evidence'

def read(name):
    with (DATA/name).open() as f:return list(csv.DictReader(f))

def results():
    cases=read('spi-differential.csv')
    by={(x['name'],int(x['auto'])):x for x in cases}
    guards={x['name']:x for x in read('spi-guard.csv')}
    releases={x['build'] for x in read('../hardware/rf-study/queue2.csv') if x['tags']=='0x30'}
    assert len(cases)==len(by)==111 and len(guards)==37
    for name in sorted(guards,key=lambda n:(n[-1],n)):
        stock,main,radio=[by[name,i] for i in (0,1,2)]
        def same(keys,*cases):
            return all(len({r[k] for r in cases})==1 for k in keys)
        keys=['ptt1','ptt3','ptt2','ptt0']
        assert [stock[k] for k in keys]==['1','','0 2','0']
        assert same(keys,stock,main,radio),name
        for row in (main,radio):
            assert row['decoded']=='1' and row['fault']==row['overruns']=='0',row
            assert all(row[k]=='1' for k in row if k.startswith('rf1_')),row
        assert main['trip']=='1' and radio['trip']=='4' and radio['reason']=='1'
        assert radio['release']==radio['denied'] and radio['unknown']==radio['service']=='1'
        assert all(radio[k]=='3' for k in radio if k.startswith('mask')),name
        assert radio['fan']=='100'
        g=guards[name]
        assert int(g['denied'])>=6 and g['mask']=='3' and g['fan']=='100'
        assert g['rf0']==str(int(not name.endswith('pk1'))) and g['fault']!='0'
        if radio['duty25']:assert (radio['duty25'],radio['duty75'])==('2500','7500')
        sensors=['t01','t02','t03','t04']
        assert same(sensors,stock,main,radio),name
        yield dict(name=name,adc=' '.join(k[1:] for k in sensors if stock[k]),ptt='match',
                   main_mask='match' if same(['mask'+str(v) for v in (1,3,2,0)],stock,main) else 'different',
                   radio_mask='locked',stock_release_site=int(name in releases),
                   observed_release=int(radio['release'])-1,
                   differing_main_words=' '.join(k[1:] for k in ('t21','t22','t23','t32') if stock[k]!=main[k]) or '-',
                   health_stock_main_radio='/'.join(x['t07'] for x in (stock,main,radio)),
                   fault=g['stimulus'],rf0_disabled=g['rf0'])

def render():
    lines=['# SPI comparison by original firmware','',
           'Each row compares the original pair with each replacement separately. Message numbers are hexadecimal. The PTT column checks the four edge sequences. Mask compares the original radio under replacement CPU1 with the original pair. Replacement CPU2 holds mask 3 throughout the sampled states.','',
           'The release site column uses the earlier [stock queue study](../hardware/SPI-ARBITRATION.md). Requests count actual release words received by AUTO radio before and during the trial, excluding the single injected release. A dash means identical sampled main words. Different initial EEPROM settings, temperatures and routing can change those payloads. Health gives decimal payloads for stock, AUTO panel and AUTO radio respectively. Only AUTO radio received periodic fan pulses. See the [experiment design](SPI-COVERAGE.md) before interpreting the differences.','',
           '| Package | ADC words | PTT | Mask | Release site | Requests | Different main words | Health | Fault stimulus | RF0 off |',
           '|---|---|---|---|---|---|---|---|---|---|']
    for x in results():
        lines.append('| {name} | {adc} | {ptt} | {main_mask} | {stock_release_site} | {observed_release} | {differing_main_words} | {health_stock_main_radio} | {fault} | {rf0_disabled} |'.format(**x))
    return '\n'.join(lines)+'\n'
if __name__=='__main__':
    (ROOT/'docs/SPI-BUILDS.md').write_text(render(),encoding='utf8')
