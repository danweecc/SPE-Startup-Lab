"""Compare the same original 1.3K virtual pair under four cooling fixtures."""
import csv
from concurrent.futures import ProcessPoolExecutor
from web_carrier import boot, key, signal, sample, ROOT, local_packages


def trace(case):
    two, flow = case
    name = "08_06_26_A_V3.pk2"
    path = next(p for p in local_packages(ROOT/"firmware").values() if p.name == name)
    lab = boot(path)
    for _ in range(3):
        if lab.r.board.power_index == 2:
            break
        key(lab, 11)
    key(lab, 13)
    lab.advance(1200)
    assert lab.r.board.power_index == 2
    fixture = dict(op="thermal", two=two, ambient=23, airflow=flow)
    lab.command(fixture)
    signal(lab, 15)
    rows = []
    q = lab.r.plant
    for ms in range(500, 30001, 500):
        lab.advance(500)
        if ms == 500:
            try:
                lab.command(fixture)
            except ValueError as exc:
                assert "release PTT" in str(exc)
            else:
                raise AssertionError("fixture changed while transmitting")
        rows.append(dict(build=name, nodes=1+int(two), airflow=flow,
                         junction=round(q.junction, 2) if two else "", **sample(lab, ms)))
        if ms == 15000:
            lab.command(dict(op="release"))
    assert rows[0]["watts"] > 1000 and rows[9]["level"] == 1
    assert rows[-1]["temp"] < max(x["temp"] for x in rows[29:]) and not rows[-1]["watts"]
    if two:
        assert rows[29]["junction"] > rows[29]["temp"]
    lab.command(dict(op="restart"))
    assert lab.r.plant.airflow == flow and (lab.r.plant.junction is not None) == two
    return rows


if __name__ == "__main__":
    with ProcessPoolExecutor(4) as pool:
        trials = list(pool.map(trace, [(False, 1), (True, 1), (True, 0.5), (True, 2)]))
    assert trials[2][-1]["temp"] > trials[1][-1]["temp"] > trials[3][-1]["temp"]
    with (ROOT/"evidence/carrier-cooling.csv").open("w", newline="", encoding="utf8") as out:
        writer = csv.DictWriter(out, fieldnames=trials[0][0])
        writer.writeheader()
        for rows in trials:
            writer.writerows(rows)
            print(rows[0]["nodes"], rows[0]["airflow"], rows[29]["temp"], rows[-1]["temp"])
