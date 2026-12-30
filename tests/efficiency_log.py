"""Synthetic only, including interruption and missing telemetry cases."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"experiments"))
from pa_efficiency import analyze,report


def row(t,**changes):
    return dict(dict(model="13K",firmware="example",level="M",band="40m",input="1",
                     antenna="1",elapsed_ms=t*1000,online="true",operate="true",
                     tx="true",forward_W=900,V=45,A=32,swr_ant=1.1,warning="",alarm=""),**changes)


rows=[row(0),row(1),row(2),row(3,tx="false"),row(4),row(5),row(6,alarm="FAULT"),
      row(7),row(8),row(9,A=0),row(10),row(11),row(12,V=15),row(13),row(14),
      row(19),row(20),row(21,level="L"),row(22),row(23),row(24,forward_W=600),
      row(25),row(26),row(27),row(28,V=float("nan"))]
data,counts=analyze(rows)
result,=report(data)
assert result[-5:]==[2,900,45,32,62.5],result
assert sum(counts.values())==len(rows)-2
print("PASS synthetic thermal export and segment boundaries")
