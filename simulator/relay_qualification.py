"""Read-only reachability on the 2K drawing. Never returns permission to switch."""
GROUPS=('selector','KIN','KOUT','filter','shunt','L','C','side','ant')

def sources(group,kin,kout,inserted=True):
    """Potential forward paths with settled contacts. No assertion of amplitude.
    Unknown shunt position uses the union of inserted and direct routes.
    """
    if group not in GROUPS:raise ValueError(group)
    if group=='selector':return {'radio1','radio2','aux'}
    if group=='KIN':return {'selected'}
    if group=='filter':return {'pa'} if kin else set()
    if group=='KOUT':return {'pa'} if kin else {'bypass'}
    if group in ('L','C','side') and not inserted:return set()
    if kin!=kout:return set()
    return {'pa'} if kin else {'bypass'}

def assess(group,kin,kout,*,moving=(),inserted=None,feedback=False,held=False):
    """Union all plausible contact positions during the requested interval."""
    paths=set()
    for a in (False,True) if 'KIN' in moving else (kin,):
        for b in (False,True) if 'KOUT' in moving else (kout,):
            for c in (False,True) if inserted is None or 'shunt' in moving else (inserted,):
                paths.update(sources(group,a,b,c))
    if group=='selector':
        reason='both radios and auxiliary path'
    elif group in ('KIN','KOUT'):
        reason='transfer contact'
    elif paths and not held:
        reason='forward path without independent hold'
    elif not feedback or moving:
        reason='contact position unconfirmed'
    else:
        reason='check reverse power and stored energy'
    return paths,reason
