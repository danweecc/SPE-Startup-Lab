"""Matched follow-up on selected completed replacement tunes in TR0003."""
from sweep_pair import Sweep, replacement, ProcessPoolExecutor, csv, sys


def replay(task):
    row,path=task
    i,f=int(row['profile']),int(row['khz'])
    z=Sweep(path).impedance(f)
    assert abs(complex(float(row['R']),float(row['X']))-z)<0.00001
    res=replacement(i,f,z)
    return [i,f,row['stock_final'],row['auto_final'],row['auto_ms'],row['auto_transitions'],*res]


if __name__=='__main__':
    with open('../hardware/tr0003-study/comparison.csv') as src:
        tasks=[(x,sys.argv[1]) for x in csv.DictReader(src) if x['auto']=='saved' and (x['khz'] in ('14282','21126') or x['profile'] in ('0','4','6','25','3'))]
    tasks.sort(key=lambda t:int(t[0]['khz']) not in (14282,21126))
    with ProcessPoolExecutor(7) as pool,open(sys.argv[2],'w',newline='') as dst:
        w=csv.writer(dst,lineterminator='\n')
        w.writerow('profile khz stock previous previous_ms previous_transitions fault result ms final transitions bits writes first_ms L C side'.split())
        for row in pool.map(replay,tasks):
            w.writerow(row)
            dst.flush()
