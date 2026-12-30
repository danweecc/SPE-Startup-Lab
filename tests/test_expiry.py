"""Reset guard scenarios and captured dual-guest observations."""
import csv
from pathlib import Path
import unittest
from reset_hold import ResetHold,scenario
from expiry_probe import power_at


def rows(name):
    with (Path(__file__).resolve().parents[1]/'hardware/release-expiry'/(name+'.csv')).open() as f:
        return list(csv.DictReader(f))


class Expiry(unittest.TestCase):
    def test_radio(self):
        self.assertEqual(power_at(7.865,2.5,ignore=True),10)
        self.assertEqual(power_at(7.865,2.5,delay=0,fall=0),0)
        self.assertAlmostEqual(power_at(7.865,2.5),.34562,places=5)
        self.assertGreater(power_at(7.865,2.5,residual=.25),.25)

    def test_guard(self):
        h=ResetHold()
        for t,quiet in enumerate([True,True,None,True,True]):
            self.assertTrue(h.sample(t,ptt=False,quiet=quiet))
        self.assertFalse(h.sample(5,ptt=False,quiet=True))
        self.assertFalse(h.sample(6,ptt=True,quiet=False))
        for name in ('ignored','invalid','held_ptt'):
            self.assertIsNone(scenario(name,2)[3])
        for name in ('false_clear','return','rail_loss'):
            self.assertGreater(scenario(name,2)[4],9)

    def test_firmware(self):
        data=rows('expiry')
        self.assertEqual(len(data),196)
        for case in ('reset','rail','hang','duplicate','miss'):
            self.assertEqual({int(r['id']) for r in data if r['case']==case},set(range(37)))
        for r in data:
            self.assertEqual(r['ee_equal'],'1')
            if r['case']=='miss':
                self.assertEqual((r['mute_ms'],r['fault2']),('','0'))
            else:
                self.assertLessEqual(float(r['mute_ms']),3)
                self.assertTrue(int(r['fault2'])&1)
        drive=rows('fast_drive')
        self.assertEqual(len(drive),74)
        for r in drive:
            self.assertEqual(r['ee_equal'],'1')
            if r['responsive']=='1':
                self.assertLess(float(r['first_quiet_ms']),float(r['first_edge_ms']))
                self.assertEqual(float(r['drive_edge_W']),0)
            else:
                self.assertFalse(r['first_quiet_ms'])
                self.assertEqual(float(r['drive_edge_W']),10)


if __name__=='__main__':
    unittest.main()
