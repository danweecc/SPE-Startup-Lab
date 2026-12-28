"""Compile the same portable bridge as AUTO and compare with the stock replay."""
import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
from build import ZIG,ROOT
from antenna_detector import ratio,stimulus


def main():
    with open('../hardware/admission-study/series.csv') as src:
        rows=list(csv.DictReader(src))
    data=[]
    for x in rows:
        i,identity,op,series,boundary=map(int,(x['id'],x['identity'],x['operate'],x['series'],x['reject_an3']))
        model=x['model']
        def add(f,r,an0,expected):
            data.append((i,identity,op,f,r,an0,int(expected)))
        add(155,boundary-1,155,x['below'])
        add(155,boundary,155,x['above'])
        if not op:
            add(155,43,111,x['tagged_tune'])
        for swr in (1,2,3,4,6):
            f,r=stimulus(model,series,op,158,(swr-1)/(swr+1),158)
            add(f,r,158,x['swr'+str(swr)])
        for f,r,a in [(10,0,10),(20,0,20),(21,8,31),(200,200,200),(155,43,217),(1023,555,600)]:
            add(f,r,a,ratio(model,series,op,f,r,a))
    with TemporaryDirectory() as tmp:
        source=Path(tmp)/'bridge.c'
        exe=Path(tmp)/'bridge.exe'
        source.write_text('#include "atu_detector.h"\nstatic const unsigned rows[][7]={\n'+
            ''.join('{'+','.join(map(str,row))+'},\n' for row in data)+
            '};\nint main(void){for(unsigned j=0;j<sizeof rows/sizeof *rows;j++){'
            'const unsigned *p=rows[j]; if(antenna_code(p[0],p[1],p[2],p[3],p[4],p[5])!=p[6]) return 1;}return 0;}')
        subprocess.run([ZIG,'cc','-I',ROOT,source,'-o',exe],check=True)
        subprocess.run([exe],check=True)
    print(len(data),'detector checks passed')


if __name__=='__main__':
    main()
