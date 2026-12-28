"""AUTO ATU control path, disposable memory and Tk load/reset smoke test."""
import sys,unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import compare_panel


class PanelTests(unittest.TestCase):
    def test_load_and_tune(self):
        r=compare_panel.Session("AUTO ATU",0)
        with TemporaryDirectory() as d:
            p=Path(d)/"load.s1p"
            p.write_text("# MHz S RI R 50\n14.05 0.27786 0.14905\n14.1 0.3 0.1\n")
            r.probe.assign(1,p)
        r.inputs(0,14050,0)
        for _ in range(320): r.step()
        r.key(9)
        for _ in range(5000):
            r.step()
            if r.r.get(132): break
        self.assertEqual(r.r.get(132),1)
        self.assertGreater(len(r.probe.history),1)
        self.assertIn('Commits 1',r.probe.display(r.r))
        self.assertFalse(r.probe.overlap)
        r.inputs(0,14200,0)
        r.step()
        self.assertTrue(r.probe.reason)
        self.assertEqual(r.probe.watts,0)
        r.close()

    def test_window(self):
        import tkinter as tk
        from tkinter import ttk
        try:
            root=tk.Tk()
        except tk.TclError as exc:
            self.skipTest(str(exc))
        root.withdraw()
        def children(parent):
            for child in parent.winfo_children():
                yield child
                yield from children(child)
        def invoke():
            widgets=list(children(root))
            next(x for x in widgets if isinstance(x,ttk.Combobox)).set('AUTO ATU')
            next(x for x in widgets if isinstance(x,(tk.Button,ttk.Button)) and x.cget('text')=='Load / reset').invoke()
            done.append(True)
        done=[]
        root.after(1,invoke)
        with patch.object(sys,'argv',['compare_panel.py','--seconds','0.4']),patch.object(tk,'Tk',return_value=root),patch('tkinter.messagebox.showerror') as error:
            compare_panel.main()
        error.assert_not_called()
        self.assertTrue(done)
