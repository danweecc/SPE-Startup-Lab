"""Generate one offline report, or validate the recorded results without stock images."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work',type=Path,help='New scratch directory for fresh runs')
    parser.add_argument('--library',type=Path,help='Optional additional local stock packages')
    parser.add_argument('--workers',type=int,default=2)
    parser.add_argument('--built',action='store_true',help='Reuse already compiled local C guests')
    parser.add_argument('--supplemental', action='store_true',
                        help='Run only the 45-label access follow-up and 37-profile failure matrix')
    args = parser.parse_args()
    if args.supplemental and not (args.work and args.library and args.built):
        parser.error('--supplemental needs --work, --library and --built (local AUTO guests)')
    if not __debug__ or args.workers<1:
        parser.error('Use assertions and at least one worker')
    env = dict(os.environ)
    roots = [str(ROOT/d) for d in ('simulator','experiments','c-lab')]
    env['PYTHONPATH'] = os.pathsep.join(roots + ([env['PYTHONPATH']] if env.get('PYTHONPATH') else []))

    def run(*cmd, cwd=ROOT):
        subprocess.run([sys.executable,*cmd],cwd=cwd,env=env,check=True)

    if args.work is None:
        run('tests/test_fidelity.py')
        run('tests/test_retention.py')
        run('tests/test_coils.py')
        run('tests/test_expiry.py')
        run('tests/test_reset_inputs.py')
        return
    work = args.work.resolve()
    work.mkdir(parents=True,exist_ok=False)
    if args.supplemental:
        options = ['--library', args.library.resolve(), '--workers', str(args.workers)]
        run('simulator/fidelity_live.py', work/'live.csv', *options)
        run('simulator/fidelity_cat.py', work, *options)
        run('simulator/fidelity_routines.py', work/'probe.csv', *options)
        run('simulator/fidelity_join.py', work)
        for script, name in [('auto_cold','cold'), ('descriptor_probe','descriptor'),
                             ('autonomous_faults','fault'), ('active_faults','active'),
                             ('async_reset','drive'),
                             ('native_storage','recovery'), ('torn_target','torn')]:
            run(script+'.py', work/(name+'.csv'), *(['--audit'] if name=='recovery' else []),
                cwd=ROOT/'c-lab')
        env['SPE_AUDIT_RESULTS'] = str(work)
        run('tests/test_fidelity.py', 'Coverage.test_supplemental_accesses',
            'Coverage.test_failure_matrix')
        print(work/'resolved.csv')
        return
    stock = work/'stock'
    auto = work/'auto'
    library = ['--library',args.library.resolve()] if args.library else []
    workers = ['--workers',str(args.workers)]
    for extra in ([],['--supplement']):
        run('simulator/fidelity_run.py',stock,*workers,*library,*extra)
    run('simulator/fidelity_static.py',stock,*library)
    run('qualify.py',auto,*workers,*(['--built'] if args.built else []),
        '--groups','audit','cat','menu','analog',cwd=ROOT/'c-lab')
    run('simulator/fidelity_report.py',stock,auto,work/'fidelity')
    print(work/'fidelity'/'README.md')


if __name__=='__main__':
    main()
