import unittest
from unittest.mock import patch
from auto_board import board
from auto_envelope import Envelope
from autonomous import Pair
from compare_panel import Session
from settings import readback


class Integration(unittest.TestCase):
    def test_definitions(self):
        rows=[board(i) for i in range(37)]
        self.assertEqual(len({b.name for b in rows}),37)
        self.assertEqual(sum('AN3' in b.cpu2_adc for b in rows),6)
        self.assertEqual(sum(b.admission==500 for b in rows),17)
        for b in rows:
            self.assertTrue(b.gpio and b.expanders)
            self.assertEqual(len(set(b.selectors)),3)
            self.assertEqual(b.fixture()[b.identity_address],b.identity)

    def test_auto_without_watch(self):
        def guard(target):
            self.assertIn(target,('1auto','2auto','1graphic'))
            return readback(target)
        with patch('autonomous.readback',guard),patch('settings.readback',guard):
            for mode in ('AUTO','AUTO SET','AUTO RF','AUTO LCD','AUTO dark'):
                with self.subTest(mode=mode):
                    s=Session(mode,0)
                    self.assertEqual(bool(s.r.get(57)),mode in ('AUTO SET','AUTO RF'))
                    self.assertEqual(s.r.get(152),int(mode=='AUTO dark'))
                    self.assertFalse(s.r.m.report()['fault'])
                    s.close()

    def test_inference_rejects_ambiguous_or_blank(self):
        from auto_board import stock_candidates
        from flash import digest
        images = (b'guest1', b'guest2')
        b = board(7)
        profiles = {7:b, 8:board(8)}
        pair = [{'sha':digest(buf)} for buf in images]
        entries = [{'id':i,'images':pair} for i in (7,8)]
        with patch('auto_board.catalog',return_value=entries), patch('auto_board.board',side_effect=profiles.get):
            self.assertEqual(stock_candidates(images,b.fixture()),[b])
            self.assertFalse(stock_candidates(images,bytes([255])*len(b.fixture())))
            self.assertFalse(stock_candidates(images[::-1],b.fixture()))
            with self.assertRaises(ValueError):
                stock_candidates(images,b.fixture()[:32])
        with patch('auto_board.stock_candidates',return_value=[b,b]):
            with self.assertRaises(ValueError):
                Pair.from_stock(images,b.fixture())

    def test_validation(self):
        for i in (-1,37):
            with self.assertRaises(ValueError):board(i)
        with self.assertRaises(ValueError):Pair(1,dark=True)
        with self.assertRaises(ValueError):Pair(1,page_test=True,graphics=True)
        with self.assertRaises(ValueError):Envelope(board(0),efficiency=0)
        for value in (1.1,-.1,float('nan')):
            with self.assertRaises(ValueError):
                Envelope(board(0)).step(.5,1,value,0,0,0,False,1)

    def test_display_timeout(self):
        r=Pair(0,graphics=True)
        r.m.panel_bus.hold=True
        r.advance(480)
        self.assertEqual(r.get(252),10)
        self.assertFalse(r.contacts())
        self.assertEqual(r.m.panel_bus.visits,0)
        self.assertTrue(r.m.wdt_feeds)

    def test_readonly(self):
        r=Pair(0)
        r.advance(350)
        for key in (17,17,16,17,17):
            r.key(key)
            r.advance(50)
        self.assertEqual(r.m.ee,r.base)
        self.assertFalse(r.m.changes)
        self.assertFalse(r.m.report()['fault'])
