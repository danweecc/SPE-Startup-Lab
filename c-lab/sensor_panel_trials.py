"""Headless exercise of panel telemetry for every replacement build."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import csv
from compare_panel import Session
from sensor_window import SensorView


def check(i):
    s=Session('AUTO Full',i)
    try:
        view=SensorView()
        for n in range(460):
            s.step()
            view.sample(s.r,n>=300)
        assert view.last and view.last['fresh'] and view.note.startswith('LAB')
        assert not s.r.m.report()['fault'] and not s.r.p.report()['fault']
        assert len(view.samples)==460 and view.pending is None
        return [i,view.last['ms'],view.last['gates'],view.last['episodes'],len(view.samples)]
    finally:
        s.close()


if __name__=='__main__':
    with ProcessPoolExecutor(6) as pool,(Path(__file__).resolve().parents[1]/'hardware/bounds-study/ic1-panel.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('id guest_ms gates episodes samples'.split())
        for row in pool.map(check,range(37)):
            w.writerow(row)
            f.flush()
