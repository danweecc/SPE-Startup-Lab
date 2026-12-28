"""Host sweep of the exact C menu, lookup and dependency functions."""
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from build import ROOT,command
from auto_board import board


def run():
    with TemporaryDirectory() as d:
        exe=Path(d)/'fields.exe'
        command('cc','-O2','-DAUTONOMOUS=1','-DHOST_SETTINGS_TEST=1',
                'field_sweep.c','dependencies.c','-o',exe)
        data=b''.join(board(i).fixture()[:65536] for i in range(37))
        result=subprocess.run([exe],cwd=ROOT,input=data,stdout=subprocess.PIPE,check=True)
        return result.stdout.decode('ascii').replace('\r','')


if __name__=='__main__':
    Path(sys.argv[1]).write_text(run(),encoding='ascii',newline='\n')
