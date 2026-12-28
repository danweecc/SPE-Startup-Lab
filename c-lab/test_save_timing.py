"""Validate the recorded matrix and run one additional virtual UART wrap test."""
from binascii import crc_hqx
from pathlib import Path
import csv
import unittest


def rows(name):
    with (Path(__file__).resolve().parents[1]/'hardware'/'save-study'/(name+'.csv')).open() as f:
        return list(csv.DictReader(f))


class Matrix(unittest.TestCase):
    def test_matched(self):
        data=rows('collisions')
        self.assertEqual(len(data),185)
        for base in rows('stress'):
            i=base['id']
            group=[r for r in data if r['id']==i]
            self.assertEqual(len(group),5)
            controls=[r for r in group if r['mode']=='control']
            self.assertEqual(len(controls),1)
            control=controls[0]
            self.assertEqual(control['peak'],base['busy_peak'])
            for mode,depth in (('nested',4),('together',1)):
                test=[r for r in group if r['mode']==mode]
                self.assertCountEqual([r['target'] for r in test],[base['busy_tick'],control['target']])
                for r in test:
                    self.assertEqual(int(r['depth']),depth)
                    self.assertEqual([int(r[k]) for k in ('timer','adc','spi','int3','int4')],[2,3,1,1,2])
                    self.assertGreaterEqual(int(r['uart']),5)
            for r in group:
                self.assertLess(int(r['peak']),28800)
                self.assertEqual(int(r['replies']),16)
                if r['commits']=='1':self.assertEqual(r['sha256'],control['sha256'])
                else:self.assertEqual(r['target'],'508')

    def test_bursts(self):
        data=rows('counter')
        self.assertCountEqual([(int(r['profile']),int(r['burst'])) for r in data],
                              [(i,j) for i in range(37) for j in range(64)])
        self.assertTrue(all(1<=float(r['quiet_ms'])<=3 for r in data))

    def test_profiles(self):
        for name in ('stress','ports','cuts','mixed','alias','bounded'):
            self.assertEqual(sorted(int(r['id']) for r in rows(name)),list(range(37)))
        self.assertTrue(all(int(r['peak'])<28800 for r in rows('startup')))
        self.assertTrue(all(r['restored_outside_journal']=='1' for r in rows('cuts')))
        self.assertTrue(all(r['commits']=='5' and int(r['cpu1_fault']) for r in rows('mixed')))


class Ring(unittest.TestCase):
    def test_wrap(self):
        from autonomous import Pair
        from oscillator import PLL
        r=Pair(7,graphics=True,journal=True,events=True,clocks=(PLL(ppm=-30),PLL(ppm=30)))
        r.advance(440)
        pos=len(r.m.tx[1])
        # Cross two 2048-byte ring boundaries with status and boot replies.
        seq=0
        for k in range(72):
            boot=k%11==6
            r.key(0xa5 if boot else 0xa0)
            r.advance(20)
            data=bytes(r.m.tx[1][pos:])
            pos+=len(data)
            self.assertEqual(data[:4],b'SP\x01'+bytes([3 if boot else 1]))
            self.assertEqual(len(data),20+int.from_bytes(data[4:6],'little'))
            self.assertEqual(crc_hqx(data[:-2],65535),int.from_bytes(data[-2:],'little'))
            if not boot:
                seq+=1
                self.assertEqual(int.from_bytes(data[10:14],'little'),seq)
        self.assertGreater(pos,4096)
        self.assertFalse(r.m.report()['fault'] or r.m.panel_bus.overrun)
