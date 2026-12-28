"""Time original SPI2 restart and subsequent reports after an interrupted word."""
import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from core_matrix import jobs
from framed_link import FramedLink
from rx28 import configured


def run(args):
    job, cpu = args
    r = configured(job, cat=True, tuner=True)
    r.board.schematic = True
    r.io.set(4, True)
    with r.cores(False):
        r.advance(3300)
    link = r.frame_model = FramedLink()
    link.inject("truncated")
    for _ in range(800):
        r.step()
        if link.awaiting:
            break
    assert link.awaiting
    start = r.time
    peer = (r.p, r.m)[cpu]
    r.reset_cpu(cpu)
    first = report = None
    while r.time < start + 1700 and r.board.live:
        r.step()
        if first is None and link.relocks:
            first = r.time - start
        if report is None and link.last and link.last[1] >> 26 == 7:
            report = r.time - start
        if report and r.spi_restart.read is not None and r.remote_status()[3] == 1:
            break
    assert peer is (r.p, r.m)[cpu]
    return [job[1], cpu+1, first, report, r.spi_restart.read, r.spi_restart.match,
            r.remote_status()[3], int(r.board.live)]


if __name__ == "__main__":
    with ProcessPoolExecutor(5) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow("build cpu frame_ms tag7_ms read_ms match_ms remote live".split())
        for row in pool.map(run, [(j, c) for j in jobs(Path(sys.argv[1])) for c in (0, 1)]):
            w.writerow(row)
            f.flush()
