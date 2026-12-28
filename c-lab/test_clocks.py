import unittest
from oscillator import Clock,PLL,WALL
from mx_io import Pins
from autonomous import Pair
from settings import edit_image
from eeprom_report import RATES
from radio_frames import frame


class ClockTests(unittest.TestCase):
    def test_lock_and_loss(self):
        d=Clock(PLL())
        for n,state in [(1999,'starting'),(1,'locking'),(1000,'running')]:
            self.assertEqual(d.advance(n*36),(0,0))
            self.assertEqual(d.state,state)
        self.assertEqual(d.advance(1),(1,1))
        d.present=False
        self.assertEqual(d.advance(WALL),(0,0))
        d.present=True
        self.assertEqual(d.advance(3001*36),(36,36))
        self.assertEqual(d.locks,2)

    def test_clocks(self):
        for s in (30,-30):
            d=Clock(PLL(start_us=0,lock_us=0,ppm=s))
            for i in range(2000):d.advance(18000)
            self.assertEqual(d.count,WALL+s*36)
            self.assertEqual(d.pb_ticks,d.count)
            d.pb_div=4
            self.assertEqual(d.advance(WALL)[1],d.count//4)
        self.assertEqual(PLL(multiply=20).sys_hz,80e6)
        with self.assertRaises(ValueError):PLL(multiply=24)
        with self.assertRaises(ValueError):PLL(input_div=1)

    def test_pads(self):
        p=Pins()
        self.assertEqual(p.level(1,10),'analog')
        p.write(0x9068,1024)
        p.write(0x860c4,1024)
        p.write(0x860f8,1024)
        p.write(0x860e4,1024)
        self.assertEqual(p.sample(1,0,[(0,0)]),0)
        p.write(0x860e8,1024)
        self.assertEqual(p.level(3,10),'Z')
        self.assertEqual(p.sample(1,0,[(0,0)]),1024)

    def test_rates(self):
        base=Pair(7,journal=True).base
        for j,rate in enumerate(RATES):
            with self.subTest(rate=rate):
                data=edit_image(7,base,{k:dict(radio='ICOM',baud=rate) for k in ('cat1','cat2')})[0]
                r=Pair(7,journal=True,restart=data,radio_modes=(j%5,(j+1)%5),clocks=(PLL(),PLL(ppm=30)))
                r.advance(250)
                for ch in r.p.serial:
                    self.assertLess(abs(ch.rate()/rate-1),.01)
                    ch.send(frame(dict(radio='ICOM',model_code=''),14050),rate)
                r.advance(300)
                self.assertEqual((r.get(35),r.get(36)),(14050,14050))

    def test_errors(self):
        r=Pair(7,clocks=(PLL(),PLL()))
        r.advance(300)
        ch=r.p.serial[1]
        ch.send(b'abc',4800)
        r.advance(20)
        self.assertEqual(ch.framing,3)
        ch.send(bytes(10),9600)
        ch.advance(36000*12)
        self.assertEqual(ch.overrun,2)
        self.assertTrue(ch.ore)
        r.advance(6)
        self.assertFalse(ch.ore)

    def test_cable_modes(self):
        from settings import choices
        opts=sorted(x['option'] for x in choices(7) if x['radio']=='KENWOOD')
        for order in (opts,opts[::-1]):
            data=edit_image(7,Pair(7,journal=True).base,{
                f'cat{i+1}':dict(radio='KENWOOD',option=opt,baud=9600)
                for i,opt in enumerate(order)})[0]
            r=Pair(7,journal=True,restart=data,clocks=(PLL(),PLL()))
            r.advance(620)
            self.assertEqual(b'IF;' in bytes(r.p.tx[1]),'STANDARD' in order[0])
            self.assertFalse(r.p.tx[0])
            for line in r.p.serial:
                line.send(frame(dict(radio='KENWOOD',model_code=''),14050),9600)
            r.advance(120)
            self.assertEqual((r.get(35),r.get(36)),(14050,14050))

    def test_torn_settings(self):
        clocks=(PLL(ppm=-30),PLL(ppm=30))
        r=Pair(7,journal=True,clocks=clocks)
        r.advance(400)
        from power_cuts import outside
        before=outside(bytes(r.m.ee))
        for key in (17,17,16,17):
            r.key(key)
            r.advance(36)
        r.key(17)
        cut=None
        for _ in range(800):
            r.advance(1)
            pending=r.m.storage.pending
            if cut is None and pending and pending[1]==0:
                cut=bytearray(r.m.ee)
                cut[:2]=pending[2][:2]
        self.assertIsNotNone(cut)
        self.assertEqual(r.get(132),1)
        b=Pair(7,journal=True,restart=bytes(cut),clocks=clocks)
        b.advance(800)
        self.assertTrue(before!=outside(bytes(r.m.ee)))
        self.assertTrue(before!=outside(bytes(cut)))
        self.assertTrue(before==outside(bytes(b.m.ee)))
        self.assertTrue(b.get(38))
        self.assertFalse(b.contacts())
        self.assertFalse(b.m.report()['fault'])

    def test_reset(self):
        for side in (1,2):
            r=Pair(7,journal=True,clocks=(PLL(),PLL()))
            r.advance(300)
            saved=bytes(r.m.ee)
            r.reset_cpu(side,independent=True)
            r.advance(180)
            self.assertEqual(r.contacts(),0)
            self.assertEqual(bytes(r.m.ee),saved)
            self.assertTrue(r.m.report()['fault'])
