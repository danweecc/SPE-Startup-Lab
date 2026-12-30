"""One reproducible virtual board definition per application label."""
import csv
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from settings import SIZE, RATES, choices, layout, catalog
from board_profiles import identify
from antenna_detector import family

ROOT=Path(__file__).resolve().parents[1]


def records(path):
    with (ROOT/path).open(encoding='utf-8-sig') as f:
        yield from csv.DictReader(f)


@dataclass(frozen=True)
class Board:
    index:int
    name:str
    model:str
    identity:int
    identity_address:int
    bands:int
    icom_code:int
    rate_offset:int
    detector:str
    admission:int
    stock_default:int
    # (identity, original admission, compiled replacement ceiling)
    revisions:tuple
    filters:str
    direction_b:int
    fan:str
    supply:str
    selectors:tuple
    decivolts:tuple
    cpu1_adc:tuple
    cpu2_adc:tuple
    expanders:tuple
    gpio:tuple

    def fixture(self,identity=None):
        """Synthetic blank device with two Icom inputs and the normal antenna grid."""
        image=bytearray([255])*SIZE
        image[1]=0
        if identity is None:
            identity=self.identity
        elif identity not in {r[0] for r in self.revisions}:
            raise ValueError("Not a recorded firmware identity")
        image[self.identity_address]=identity
        start=0x8001 if self.bands==10 else 0x8100
        image[start:start+4*self.bands]=bytes((0x21,0 if self.bands==12 else 3))*(2*self.bands)
        if self.bands==12:
            image[0x2c]=0
        for base in (0x8029,0x8044):
            image[base]=self.icom_code
            image[base+self.rate_offset]=RATES.index(9600)
        return bytes(image)


@lru_cache(None)
def resources():
    data={}
    for row in records('hardware/peripheral-study/registers.csv'):
        if not row['stock_phases'] or row['type'] not in ('adc','gpio','expander'):
            continue
        data.setdefault((row['build'],row['type'],row['cpu']),set()).add(row['resource'])
    return data


@lru_cache(None)
def limits():
    from tune_tables import tables
    return tables()[1]


@lru_cache(None)
def board(i):
    items=catalog()
    if not 0<=i<len(items): raise ValueError('Unknown board profile')
    item=items[i]
    name=item['name']
    model,path,direction,big,fan=identify(*(x['sha'] for x in item['images']),name)
    if model=='Unknown' or big!=name.endswith('pk1'): raise ValueError(name)
    admission,=[x for x in records('evidence/admission-37.csv') if x['build']==name and x['default']=='1']
    guards=limits()
    stock=[r for r in records('hardware/admission-study/identities.csv') if r['build']==name]
    default,=[int(r['identity']) for r in stock if r['default']=='1']
    revisions=tuple((int(r['identity']),int(r['limit']),guards[i,int(r['identity'])]) for r in stock)
    icom,=[x for x in choices(i) if x['radio']=='ICOM']
    if big:
        levels=(300,350,480)
        selectors=(3,1,0)
    else:
        levels=(360,441,503) if name.endswith('pk2') else (320,380,480)
        row=next(x for x in records('hardware/power-study/power-path.csv')
                 if x['build']==name and x['case']=='default' and x['step']=='0')
        selectors=tuple(int(row[k]) for k in ('low','mid','max'))
    def seen(kind,cpu):
        return tuple(sorted(resources().get((name,kind,cpu),())))
    def both(kind):
        return tuple(cpu+'/'+s for cpu in ('1','2') for s in seen(kind,cpu))
    return Board(i,name,model,int(admission['identity']),179 if big else 156,
                 layout(i)>>8&255,int(icom['code']),int(icom['baud_index_offset']),
                 family(item['images'][0]['sha']),int(admission['limit']),default,revisions,path,direction,fan,
                 'RG1:0' if big else 'P1',selectors,levels,seen('adc','1'),seen('adc','2'),
                 both('expander'),both('gpio'))


def stock_candidates(images, eeprom):
    """Known stock pair plus EEPROM, without interpreting the filename as hardware."""
    from flash import digest
    if len(images) != 2 or len(eeprom) != SIZE:
        raise ValueError("Expected two stock applications and a complete virtual EEPROM")
    key = tuple(digest(buf) for buf in images)
    candidates = []
    for row in catalog():
        if tuple(x['sha'] for x in row['images']) != key:
            continue
        b = board(row['id'])
        identity = eeprom[b.identity_address]
        if identity != 255 and any(identity == v[0] for v in b.revisions):
            candidates.append(b)
    return candidates
