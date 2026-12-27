"""Change the dwell time on 20 m without changing keying or the 40 m target."""

from bias_probe import jobs, Path, replay, ProcessPoolExecutor, sys, json

if __name__ == "__main__":
    builds = list(jobs(Path(sys.argv[1])))
    ids = (
        (16, 7, 1, 2, 6, 8, 17, 18, 19, 25, 28, 34, 35, 36)
        if "--all-ra7" in sys.argv
        else (16, 7)
    )
    cases = [(builds[i], "control", d) for i in ids for d in range(-112, 129, 16)]
    with ProcessPoolExecutor(3) as pool, open(sys.argv[2], "w") as f:
        for job, r in zip(cases, pool.map(replay, cases)):
            print(json.dumps(dict(r, offset=job[2])), file=f, flush=True)
