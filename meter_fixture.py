"""Private RAM snapshots of original PTT standby. Do not distribute snapshots."""

from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from core_matrix import jobs
from rx28 import fixture
import sys


def capture(job):
    i = job[0]
    r = fixture(job, True, True)
    assert "Standby" in "".join(r.m.screen())
    r.setptt(1)
    r.m.adc[:6] = [111, 22, 155, 43, 84, 75]
    r.advance(r.time + 820)
    assert "RTX" in "".join(r.m.screen())
    (Path(sys.argv[2]) / f"{i}-ptt.ram").write_bytes(bytes(r.m.u.mem_read(0, 8192)))
    print(i, r.m.screen()[2], flush=True)


if __name__ == "__main__":
    Path(sys.argv[2]).mkdir(exist_ok=True)
    with ProcessPoolExecutor(5) as p:
        list(p.map(capture, jobs(Path(sys.argv[1]))))
