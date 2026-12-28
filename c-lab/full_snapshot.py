"""Offline full EEPROM rollback into a new workspace. No physical transport."""
import argparse
from hashlib import sha256
from pathlib import Path
from durable_loader import session
from page_bus import pending, RESERVE
from recovery import pack, unpack, verify
from settings_store import create, update


def read_clean(path,original=False):
    # Validate both sides of the read. Reject pending journal overlays and
    # a concurrent workspace update instead of exporting a stale generation.
    result=update(path,original=original)
    with session(path) as db:
        if pending(db):
            raise ValueError('recover pending pages before taking a snapshot')
        order='ASC' if original else 'DESC'
        row=db.execute('SELECT build,generation,image FROM watch ORDER BY generation '+order+' LIMIT 1').fetchone()
        if row!=result[:3]:
            raise ValueError('workspace changed during snapshot')
    return result


def export(source,archive,original=False):
    current=read_clean(source,original)
    payload=pack(current)
    with archive.open('xb') as out:
        out.write(payload)
    if unpack(archive.read_bytes())!=current[:3]:
        raise ValueError('snapshot readback failed')
    return sha256(current[2]).hexdigest()


def rollback(source,archive,destination=None):
    target=archive.read_bytes()
    current=read_clean(source)
    info=verify(current,target)
    i,n,data=unpack(target)
    # Bind to the exact pre-provisioning image. Profile numbers alone do not
    # distinguish two units of the same series with different calibration.
    if read_clean(source,True)[2]!=data:
        raise ValueError('snapshot differs from generation zero of this workspace')
    info['journal_bytes_changed']=sum(x!=y for x,y in zip(data[RESERVE],current[2][RESERVE]))
    if destination is not None:
        create(destination,i,data)
        if update(destination)[:3]!=(i,0,data):
            raise ValueError('full rollback readback failed')
    return info


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='action',required=True)
    for name in ('snapshot','compare','rollback'):
        cmd=sub.add_parser(name)
        cmd.add_argument('source',type=Path)
        cmd.add_argument('archive',type=Path)
        if name=='rollback':cmd.add_argument('destination',type=Path)
        if name=='snapshot':cmd.add_argument('--original',action='store_true')
    args=parser.parse_args()
    if args.action=='snapshot':print(export(args.source,args.archive,args.original))
    else:print(rollback(args.source,args.archive,getattr(args,'destination',None)))
