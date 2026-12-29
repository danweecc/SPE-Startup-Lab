import csv,unittest
from pathlib import Path
from dataclasses import fields,replace
from web_lab import catalog
from mixed_supply import Evidence,Mode

folder=Path(__file__).resolve().parents[1]/'evidence'
def rows(name):
    with (folder/(name+'.csv')).open() as f:
        return list(csv.DictReader(f))

class Stock(unittest.TestCase):
    def test_timer(self):
        paths=rows('release-paths')
        self.assertEqual({r['name'] for r in paths},{x['name'] for x in catalog()})
        self.assertEqual(sum(bool(r['standby_wire']) for r in paths),11)
        self.assertEqual(sum(bool(r['operate_wire']) for r in paths),33)
        for r in paths:
            self.assertEqual(r['standby_mask'],'1')
            self.assertEqual(r['operate_mask'],'1' if r['call'] else '3')
            if r['standby_wire']:
                self.assertEqual((r['standby_wire'],r['handoff_wire']),('7.0','13.0'))
            elif r['call']:
                self.assertEqual(int(r['guard_ram'],16),int(r['operate_ram'],16)+2)
        data=rows('release-timer')
        self.assertEqual(len(data),370)
        for r in data:
            if r['enqueue']:self.assertEqual(r['caller'],r['site'])
            if r['ptt']=='1':self.assertEqual(r['rf1'],str(int(r['mode']=='standby')))

    def test_fan(self):
        data=rows('health-timer')
        self.assertEqual(len(data),37)
        self.assertEqual(sum(x['peak1']=='100' for x in data),13)
        for r in data:
            for k in '1234':
                self.assertEqual(r['hot'+k],r['peak1'])
                self.assertEqual(float(r['last'+k+'_ms']),max(0,int(r['peak'+k])-.5))

    def test_mode(self):
        for bit in range(26):
            decoded=Mode.decode(1<<bit)
            result=sum(getattr(decoded,f.name)<<s for f,s in zip(fields(Mode),(0,1,4,6,7,8,12,16,24,25)))
            self.assertEqual(result,1<<bit)
        for value in (-1,1<<26):
            with self.assertRaises(ValueError):Mode.decode(value)

    def test_missing(self):
        full=Evidence(**{f.name:True for f in fields(Evidence)})
        self.assertFalse(full.missing())
        for field in fields(Evidence):
            for v in (False,None):
                self.assertEqual(replace(full,**{field.name:v}).missing(),[field.name])

    def test_rail(self):
        data=rows('mixed-rail')
        self.assertEqual(len({(r['name'],r['auto'],r['level']) for r in data}),222)
        for row in data:
            self.assertLess(abs(float(row['target'])-float(row['feedback'])),.0782)  # one ADC code
            self.assertGreaterEqual(float(row['stable_ms']),50)
            self.assertGreater(float(row['discharge_500']),0)
            self.assertLess(float(row['discharge_3700']),.05)
            self.assertEqual(row['fault'],'0')
