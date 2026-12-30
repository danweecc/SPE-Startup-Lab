"""Host cross-check of the CPU1 probe conversion at all 10-bit codes."""
from pathlib import Path
import subprocess
import tempfile
import unittest
import ctypes as ct
from auto_board import board
from power_pickoff import sample
from web_rf import pa_forward_gain


class ProbeConversion(unittest.TestCase):
    def test_all_codes(self):
        source = """
#include "probe_cal.h"
int convert(unsigned id, unsigned identity, unsigned *sample) {
    return calibrate_probe(id,identity,sample);
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            dll = Path(tmp)/'convert.dll'
            subprocess.run(['gcc','-std=c99','-Wall','-Werror','-shared','-fPIC',
                            '-I',str(Path(__file__).parent),'-x','c','-','-o',str(dll)],
                           check=True,input=source,text=True)
            lib=ct.CDLL(str(dll))
            convert=lib.convert
            convert.argtypes=(ct.c_uint,ct.c_uint,ct.POINTER(ct.c_uint))
            fixture=ct.c_uint*7
            try:
                total=0
                for i in range(37):
                    b=board(i)
                    for identity,_,_ in b.revisions:
                        total+=1
                        f=sample(b.name,5,False)[0]
                        gain=pa_forward_gain(b.name,False,1 if identity==61 else 2)
                        rev=f*gain//100
                        for value in range(1024):
                            scan=fixture(value,value,value,value,1,23,50)
                            self.assertTrue(convert(i,identity,scan))
                            expected=round(value*112/f)
                            self.assertEqual(list(scan),[expected,round(value*112/rev),expected,expected,1,23,50])
                self.assertEqual(total,99)
                for i,identity in [(37,25),(35,0)]:
                    self.assertFalse(convert(i,identity,fixture()))
            finally:
                import sys
                if sys.platform=='win32':
                    import _ctypes
                    _ctypes.FreeLibrary(lib._handle)


if __name__=='__main__':
    unittest.main()
