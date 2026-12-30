"""Local build approval. Only an operator on the host can add a build."""
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
import json,re,sys

BASE=Path(__file__).resolve().parent/'c-lab'/'build'
APPROVED=BASE/'approved'
FILES=('cpu1graphic.elf','cpu1auto.elf','cpu2auto.elf')

BUNDLED='v0_28_0'
NORMAL='v0_27_0'
PREVIOUS='v0_26_0'
CALIBRATED='v0_25_0'
LEGACY='v0_24_0'
SNAPSHOT=BASE.parent/'bundled'/BUNDLED

def pickup_available(cpu="cpu1graphic.elf", version=BUNDLED):
    if version not in (BUNDLED,"current"):return False
    source=SNAPSHOT if version==BUNDLED else BASE
    if cpu not in FILES[:2] or not (source/"cpu2auto.elf").is_file():
        return False
    try:
        return b"independent_rf_block" in (source/cpu).read_bytes()
    except OSError:
        return False

def versions():
    return [BUNDLED,NORMAL,PREVIOUS,CALIBRATED,LEGACY,'current']+sorted(d.name for d in APPROVED.glob('*') if (d/'manifest.json').is_file() and re.fullmatch('[A-Za-z0-9_-]{1,40}',d.name))

def approve(label):
    if not re.fullmatch('[A-Za-z0-9_-]{1,40}',label) or label.lower() in ('current',BUNDLED,NORMAL,PREVIOUS,CALIBRATED,LEGACY):
        raise ValueError('Use a short unique label with letters, digits, underscore or hyphen')
    data={n:(BASE/n).read_bytes() for n in FILES}
    dest=APPROVED/label
    dest.mkdir(parents=True,exist_ok=False)
    for name,raw in data.items():(dest/name).write_bytes(raw)
    (dest/'manifest.json').write_text(json.dumps({n:sha256(b).hexdigest() for n,b in data.items()},indent=2))

def folder(version):
    if version=='current':return BASE
    if version not in versions():raise ValueError('Unapproved build')
    path=SNAPSHOT if version==BUNDLED else APPROVED/version
    if version in (NORMAL,PREVIOUS,CALIBRATED,LEGACY):path=BASE.parent/'bundled'/version
    manifest=json.loads((path/'manifest.json').read_text())
    if any(sha256((path/n).read_bytes()).hexdigest()!=manifest[n] for n in FILES):
        raise ValueError('Approved binary has changed')
    return path

@contextmanager
def selected(slots):
    if not any(s.version!='current' for s in slots.values()) and 'build' not in sys.modules:
        yield
        return
    from build import image_dirs
    token=image_dirs.set({str(i):folder(s.version) for i,s in slots.items()})
    try:yield
    finally:image_dirs.reset(token)

if __name__=='__main__':
    if len(sys.argv)!=2:raise SystemExit('python web_builds.py LABEL')
    approve(sys.argv[1])
    print('Approved',sys.argv[1])
