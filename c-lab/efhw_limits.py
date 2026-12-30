"""Compute quantized standby probe thresholds for the recorded stock identities."""
from auto_board import board
from antenna_detector import ratio, stimulus
from plant import counts
from efhw_report import write
from efhw_bench import ROOT

def audit():
    results=[]
    f=counts(50,5)[0]
    for i in range(37):
        profile=board(i)
        for identity,stock,compiled in profile.revisions:
            series=1 if identity==61 else 2
            def reading(hundredths):
                g=(hundredths-100)/(hundredths+100)
                a,b=stimulus(profile.detector,series,False,f,g,f)
                return ratio(profile.detector,series,False,a,b,f)
            boundary=next(v for v in range(300,400) if reading(v)>=350)
            assert reading(boundary-1)<350<=reading(boundary)
            results.append(dict(profile=i,build=profile.name,identity=identity,
                stock_limit=stock,compiled_table=compiled,auto_limit=350,detector=profile.detector,
                an2=f,last_below=(boundary-1)/100,first_trip=boundary/100,
                code_below=reading(boundary-1),code_trip=reading(boundary)))
    return results

if __name__=="__main__":
    from collections import Counter
    values=audit()
    print(Counter((r["stock_limit"],r["compiled_table"]) for r in values))
    print(Counter(r["first_trip"] for r in values))
    write(ROOT/"hardware/efhw-6m/limits.csv",values)
