"""Rebuild and exercise offline guest pairs. No vendor packages required."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
import hashlib
from pathlib import Path
from build import build,readback
from pair_audit import audit

HEADERS={
    'full_tune':'id commit_ms pulses L C side overlap overruns',
    'keyed_alarm':'id source inhibit_ms rf1_ms kin_after_release_ms held_contacts kout_after_release_ms',
    'entry':'id fill vector1 vector2 feeds1 feeds2 scan1 scan2',
    'full':'id dark persisted_bytes cat_khz next_flip_upper_ms fault_upper_ms flips overruns telemetry_frames',
    'cpu2':'id build scan PR3 OC1 OC2 stopped_tach RA14 RA15 aux_trips module_trip',
    'cat':'id cat1_khz cat2_khz band1 band2',
    'menu':'id radio changed_bytes commits contacts_open recovered',
    'analog':'id detector rise steady changed_reverse tail current current_tail pulses overlap ms saves fault',
    'lcd':'id dark first_ms next_ms flips overruns host_visits frame',
    'loss':'id case notices acks drops last_probe_ms fault_ms fault1 fault2',
    'cold':'id build clock_return_ms frames cold_ms cold_frames',
    'key':'id build side reads cpu1_feeds cpu2_feeds frames target_dV key held_drive quiet trip',
    'supply':'id build level target_dV qualified_ms standby_50ms_dV',
    'tune':'id build address commit_ms pulses overlap L C side bare_swr final_swr recovered no_rewrite',
    'radio':'id build input radio target original set_restore_frames scenario audit',
    'event':'id case cpu offset_half_ms_or_torn_bytes last_active_ms contacts fault1 fault2 initial_contacts',
}
CASES={'entry':[85,170,255],'loss':['notice','ack','all'],'key':[1,2],'radio':[0,1],'event':['shutdown','write']}


def check(task):
    name,i,k=task
    if name=='keyed_alarm':
        from keyed_alarm import trial
        return trial(i)
    if name=='entry':
        from entry_audit import trial
        return trial(i,k)
    if name=='full_tune':
        from full_trial import tune
        return tune(i)
    if name=='full':
        from full_trial import trial
        return trial(i)
    if name=='cpu2':
        from cpu2_matrix import trial
        return trial(i)
    if name=='cat':
        from pair_audit import cat
        return cat(i)
    if name=='menu':
        from auto_menu import trial
        return trial(i)
    if name=='analog':
        from auto_envelope import trial
        return trial(i)
    if name=='lcd':
        from auto_display import trial
        return trial(i)
    if name=='loss':
        from restart_loss import trial
        return trial(i,k)
    if name=='key':
        from autonomous import trial
        return trial(i,k)
    if name=='cold':
        from auto_cold import run
        return run(i)
    if name=='supply':
        from pin_supply import trial
        return trial(i)
    if name=='tune':
        from auto_probe import trial
        return trial(i,True)
    if name=='radio':
        from auto_radio import run
        return run(i,k)
    if name=='event':
        from stability_trials import trial
        row=trial((i,k))
        return row+['']*(9-len(row))
    raise ValueError(name)


def main():
    if not __debug__: raise RuntimeError('Enable assertions')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out',type=Path)
    parser.add_argument('--workers',type=int,default=6)
    parser.add_argument('--groups',nargs='+',choices=['audit',*HEADERS],default=['audit',*HEADERS])
    parser.add_argument('--built',action='store_true',help='Reuse existing local binaries')
    parser.add_argument('--profile',type=int,choices=range(37))
    args=parser.parse_args()
    out=args.out
    out.mkdir(parents=True,exist_ok=True)
    ids=range(37) if args.profile is None else [args.profile]
    if not args.built:
        build(watch=True)
        build(watch=True,strict=True)
        build(watch=True,autonomous=True)
    need_display=bool({"lcd","full","entry","full_tune"}.intersection(args.groups))
    if need_display and not args.built:
        build(watch=True,autonomous=True,graphics=True)
    signature=''.join(f'{hashlib.sha256(readback(n)).hexdigest()}  {n}\n'
                      for n in ['1watch','2watch','2strictwatch','1auto','2auto'])
    manifest=out/'guests.sha256'
    if manifest.exists() and manifest.read_text()!=signature:
        raise ValueError('Use a fresh output directory for changed binaries')
    manifest.write_text(signature,encoding='ascii',newline='\n')
    if need_display:
        display=out/'display.sha256'
        digest=hashlib.sha256(readback('1graphic')).hexdigest()+'  1graphic\n'
        if display.exists() and display.read_text()!=digest:
            raise ValueError('Use a fresh output directory for a changed display guest')
        display.write_text(digest,encoding='ascii',newline='\n')
    with ProcessPoolExecutor(args.workers) as pool:
        for name in args.groups:
            print('Running',name,flush=True)
            if name=='audit':
                from pair_audit import revisions
                revisions(out,pool,ids)
                audit(out,pool,ids)
                with (out/'parity.csv').open() as f:
                    rows=list(csv.DictReader(f))
                assert len(rows)==3*len(ids) and all(not r['differences'] for r in rows)
                continue
            tasks=[(name,i,k) for i in ids for k in CASES.get(name,[None])]
            with (out/(name+'.csv')).open('w',newline='') as f:
                w=csv.writer(f,lineterminator='\n')
                fields=HEADERS[name].split()
                w.writerow(fields)
                for task,row in zip(tasks,pool.map(check,tasks),strict=True):
                    assert len(row)==len(fields) and row[0]==task[1],(task,row)
                    w.writerow(row)
                    f.flush()
            print('PASS',name,len(tasks),flush=True)


if __name__=='__main__':
    main()
