"""Offline HTTP tests. Supply SPE_WEB_IMAGE for the optional two-tab test."""
import json
import os
import threading
import unittest
import uuid
from pathlib import Path
from http.client import HTTPConnection
from web_lab import Server


class Browser(unittest.TestCase):
    def setUp(self):
        self.s=Server()
        self.addCleanup(self.s.server_close)
        threading.Thread(target=self.s.serve_forever,daemon=True).start()
        self.addCleanup(self.s.shutdown)
        self.tab=str(uuid.uuid4())

    def post(self,op=None,image=None,**headers):
        conn=HTTPConnection(*self.s.server_address,timeout=20)
        try:
            h={"X-Lab":self.tab,"Authorization":"Bearer "+self.s.token,"Origin":self.s.origin}
            h.update(headers)
            conn.request("POST","/api" if image is None else "/upload",
                         json.dumps({"op":op}) if image is None else image,h)
            reply=conn.getresponse()
            return reply.status,json.loads(reply.read())
        finally:
            conn.close()

    def test_no_remote_tcp_control(self):
        self.s.isolate=True
        status,reply=self.post("tcp")
        self.assertEqual(status,400)
        self.assertIn("local web server",reply["error"])

    def test_access(self):
        self.assertEqual(self.post("catalog",Origin="https://example.invalid")[0],403)
        self.assertEqual(self.post("catalog",Authorization="")[0],403)
        self.assertEqual(len(self.post("catalog")[1]["builds"]),37)
        self.assertEqual(self.post(image=b"invalid")[0],400)
        self.assertEqual(self.post("poll",**{"X-Lab":str(uuid.uuid4())})[0],409)

    @unittest.skipUnless(os.getenv("SPE_WEB_IMAGE"),"optional local firmware")
    def test_tabs(self):
        raw=Path(os.environ["SPE_WEB_IMAGE"]).read_bytes()
        one=self.tab
        self.assertEqual(self.post(image=raw)[0],200)
        self.tab=str(uuid.uuid4())
        self.assertEqual(self.post("poll")[0],409)
        self.assertEqual(self.post(image=raw)[0],200)
        self.post("step")
        self.assertFalse(self.post("poll")[1]["running"])
        self.assertTrue(self.post("poll",**{"X-Lab":one})[1]["running"])
        self.post("unload")
        self.assertEqual(self.post("poll",**{"X-Lab":one})[0],200)

class Programming(unittest.TestCase):
    def test_per_side_verify(self):
        from web_bench import Slot, program, PAGE
        a,b=bytes(PAGE),bytes([1])*PAGE
        slots={1:Slot(1,'a.pk2',a,{'id':0}),2:Slot(2,'b.pk2',b,{'id':1})}
        for old,expected in [((a,None),[2]),((None,b),[1]),((None,None),[2,1])]:
            report=program(slots,old,0)
            self.assertEqual(report['programmed'],expected)
            self.assertTrue(report['boot'])
            for page in range(1,len(expected)+1):
                cut=program(slots,old,page)
                self.assertFalse(cut['complete'])
                self.assertTrue(cut['boot'] and cut['erased'])
                self.assertEqual(cut['side'],expected[page-1])
        with self.assertRaises(ValueError):program(slots,(a,None),2)
        self.assertTrue(program({1:slots[1],2:Slot(2,'cpu2auto.elf',b)},(None,None),0)['complete'])
        with self.assertRaises(ValueError):
            program({1:slots[1],2:Slot(2,'b.pk3',b,{'id':2})},(None,None),0)

    def test_idle_staged(self):
        from web_lab import Lab
        with Server() as server:
            lab=Lab()
            server.labs['test']=lab
            lab.slots[1]=True
            lab.touched-=5
            server.service_actions()
            self.assertIn('test',server.labs)
            lab.touched-=901
            server.service_actions()
            self.assertFalse(server.labs)

    @unittest.skipUnless(os.getenv("SPE_WEB_IMAGE"),"optional local firmware")
    def test_preserve(self):
        from web_lab import Lab
        lab=Lab()
        path=Path(os.environ["SPE_WEB_IMAGE"])
        lab.install(path.read_bytes(),path.name)
        lab.running=False
        lab.command(dict(op="backup"))
        lab.r.m.ee[120000]^=1
        self.assertEqual(lab.command(dict(op="diff"))['count'],1)
        original=lab.r
        report=lab.command(dict(op="program",cut=3))
        self.assertFalse(report["flash"]["complete"])
        self.assertIs(lab.r,original)
        expected=lab.backup[120000]
        lab.command(dict(op="restore"))
        self.assertEqual(lab.r.m.ee[120000],expected)
        lab.command(dict(op="pins",lines=[True,True,False,True,False,False],ptt=3))
        state=lab.command(dict(op="advance",ms=20))
        self.assertTrue(state["bench"]["remote"])
        self.assertEqual(state["ptt"],3)
        with self.assertRaises(ValueError):lab.command(dict(op="restore"))
        lab.command(dict(op="release"))
        lab.command(dict(op="reset",side=2))
        lab.command(dict(op="reset",side=1))

    def test_reset_probe(self):
        from web_bench import program, Slot, PAGE
        from web_recovery import Interrupted
        image=bytearray(PAGE*3)
        image[0x17f4:0x17f8]=bytes([255])*4
        slots={i:Slot(i,'sample.pk2',bytes(image),{'id':0}) for i in (1,2)}
        saved=[]
        program(slots,(None,None),2,on_cut=lambda *args:saved.append(Interrupted(*args)))
        a,b=saved[0].cycle(),saved[0].cycle()
        self.assertEqual(a['chips'],b['chips'])
        self.assertEqual(b['cycles'],2)
        self.assertEqual(b['chips'][1]['result'],'erased application entry')
        self.assertEqual(b['chips'][1]['mismatch'],[1,2])
        self.assertTrue(program(slots,saved[0].banks,0)['complete'])

    def test_spi_report(self):
        import runpy
        root=Path(__file__).resolve().parents[1]
        report=runpy.run_path(str(root/'tests/spi_report.py'))
        self.assertEqual(report['render'](),(root/'docs/SPI-BUILDS.md').read_text(encoding='utf8'))

    def test_mixed_results(self):
        import csv
        from web_lab import catalog
        path=Path(__file__).resolve().parents[1]/'evidence'/'mixed-spi.csv'
        with path.open() as f:rows=list(csv.DictReader(f))
        self.assertEqual(len(rows),74)
        self.assertEqual({(x["name"],int(x["replacement"])) for x in rows},
                         {(x["name"],i) for i in (1,2) for x in catalog()})
        for x in rows:
            self.assertTrue(all(int(x[k])>0 for k in ('config1','config2','mode','health','adc','cat1','consumed_type')))
            self.assertEqual([x[k] for k in ('press','observed','release','lcd_change','fault','startup_fault','lost_fault','overruns','rf1')],list('110100101'),x)

    def test_mixed_cat(self):
        import csv
        from web_lab import catalog
        path=Path(__file__).resolve().parents[1]/'evidence'/'mixed-cat.csv'
        with path.open() as f:rows=list(csv.DictReader(f))
        self.assertEqual(len(rows),74)
        self.assertEqual({(x['name'],int(x['replacement'])) for x in rows},
                         {(x['name'],i) for i in (1,2) for x in catalog()})
        shared={x['name'] for x in rows if x['shared']=='1'}
        self.assertEqual(len(shared),8)
        for x in rows:
            self.assertEqual((x['fault'],x['overruns']),('0','0'),x)
            self.assertEqual((x['cat1'],x['ram1']),('14250','14250'),x)
            if x['name'] in shared:
                self.assertEqual(x['cat2'],'',x)
                if x['replacement']=='2':
                    self.assertEqual([x[k] for k in ('ram2','active_after','cat_after','ram_after','fault_after')],
                                     ['14250','1','7100','7100','0'],x)
                else:
                    self.assertEqual(x['ram2'],'0',x)
                    self.assertEqual([x[k] for k in ('active_after','cat_after','ram_after','fault_after')],
                                     ['1','7100','7100','0'],x)
            else:self.assertEqual((x['cat2'],x['ram2']),('7100','7100'),x)

    def test_isolated(self):
        from web_worker import Worker
        a,b=Worker(),Worker()
        try:
            self.assertNotEqual(a.process.pid,b.process.pid)
            self.assertEqual(a.handle(dict(op='slots'),None,0,''),dict(slots=[]))
            a.close()
            self.assertEqual(b.handle(dict(op='slots'),None,0,''),dict(slots=[]))
        finally:
            a.close()
            b.close()
