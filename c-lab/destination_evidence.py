"""Join stock memory and output traces. Sweep illustrative off-state PA coupling."""
import csv
from collections import defaultdict
from pathlib import Path
from analog_rf import AnalogRF
from pa_feedback import transfer

OUT = Path(__file__).resolve().parents[1] / "hardware/bounds-study"


def rows(name):
    with (OUT / (name + ".csv")).open() as f:
        yield from csv.DictReader(f)


def group(name, case):
    groups = defaultdict(list)
    for r in rows(name):
        if r["case"] == case:
            groups[r["build"], r["target"]].append(r)
    return groups


def mapping():
    ram = group("destination-ram", "loss")
    signals = group("destination-io", "mid")
    for key, (trial,) in group("destination", "loss").items():
        t = int(trial["first_us"])
        events = ram[key]
        band = next(x for x in events if x["field"] == "band")
        row = next(x for x in events if x["field"] == "row" and x["op"] == "write")
        read = next((x for x in events[events.index(row)+1:] if x["op"] == "read"
                     and x["value"] == row["value"]), {})
        out = dict(build=key[0], target=key[1], band_pc=band["pc"], row_pc=row["pc"],
                   row=row["value"], lead_us=t-int(row["us"]), first_us=t,
                   read_pc=read.get("pc"), read_us=read.get("us"), read_khz=read.get("khz"))
        pins = signals[key]
        at = next(x for x in reversed(pins) if int(x["us"]) <= t)
        for name in ("RF1","KIN","KOUT","RF0","RA7","ALC","P0","mask","E20","E21","E22"):
            out[name] = at[name]
            changes = [x for i,x in enumerate(pins) if i and x[name] != pins[i-1][name]]
            out[name+"_first_us"] = changes[0]["us"] if changes else ""
            out[name+"_next_us"] = next((x["us"] for x in changes if int(x["us"]) > t), "")
            if name.startswith("E"):
                bits = 0
                for x in changes:
                    bits |= int(x[name]) ^ int(pins[0][name])
                out[name+"_changed"] = hex(bits)
        yield out


def passive():
    for khz in (3600,7140,7160,14060,21200,28500,50500):
        for rout in (6,12,24):
            for turns in (None,0.25,0.5,1):
                watts = 8 * transfer(khz, rout=rout, turns=turns)
                out = dict(khz=khz, rout=rout, turns=turns, mw=round(watts*1000,6))
                for label, start, power in (("cold",0,watts),("tail",90,watts),("zero",90,0)):
                    model = AnalogRF()
                    if start:
                        model.step(start,0,0,8,10)
                    for ms,dt in ((1,1),(10,9)):
                        codes = model.step(power,0,0,8,dt)
                        for pin in (0,2,4):
                            out[f"{label}_{ms}ms_AN{pin}"] = codes[pin]
                yield out


if __name__ == "__main__":
    for name, data in (("destination-map",list(mapping())), ("destination-passive",list(passive()))):
        with (OUT / (name+".csv")).open("w",newline="") as f:
            writer = csv.DictWriter(f,fieldnames=data[0],lineterminator="\n")
            writer.writeheader()
            writer.writerows(data)
