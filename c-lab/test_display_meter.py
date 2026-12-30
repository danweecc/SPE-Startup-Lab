"""Compare the actual C display window with a rational reference."""
import ctypes
from pathlib import Path
import subprocess
import tempfile
import unittest


class Display(unittest.TestCase):
    def test_ratio(self):
        src = """
#include "display_meter.h"
static struct display_meter m;
unsigned feed(unsigned f,unsigned r,unsigned kind,unsigned fr,unsigned rr) {
    unsigned raw[]={f,r,f,r};
    meter_scan(&m,raw,kind,fr,rr);
    return meter_ratio(&m,0)*10000+meter_ratio(&m,1);
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"meter.dll"
            subprocess.run(["gcc","-Wall","-Werror","-shared","-fPIC","-I",
                            str(Path(__file__).parent),"-x","c","-","-o",str(path)],
                           input=src,text=True,check=True)
            lib=ctypes.CDLL(str(path))
            try:
                feed=lib.feed
                def ratio(f,r):
                    if not f: return 0
                    if r>=f: return 9999
                    return min(9999,(200*(f+r)+f-r)//(2*(f-r)))
                for kind,a,b in [(1,1,1),(2,52,85),(2,39,58),(1,1,1)]:
                    self.assertEqual(feed(0,0,kind,a,b),0)
                    seq=[]
                    for x,y in [(90,28),(90,29)]*20+[(1023,1022)]*10+[(90,100)]*12:
                        seq=(seq+[(x,y)])[-8:]
                        f,r=map(sum,zip(*seq))
                        self.assertEqual(divmod(feed(x,y,kind,a,b),10000),
                            (ratio(f*b,r*a),ratio(f*100,r*(111 if kind==2 else 100))))
            finally:
                import sys
                if sys.platform=="win32":
                    import _ctypes
                    _ctypes.FreeLibrary(lib._handle)


if __name__=="__main__":
    unittest.main()
