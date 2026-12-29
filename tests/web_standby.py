"""Compare a stock virtual standby LCD with known forward power, 40 m."""
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import sys,re
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from web_lab import Lab,ROOT,local_packages

def trial(path):
    lab=Lab()
    lab.install(path.read_bytes(),path.name)
    lab.running=False
    lab.advance(10500)
    lab.command(dict(op="signal",khz=7140,watts=5,gain=12,port=1,ant=1,r=50,x=0,enabled=True,ptt=True))
    lab.advance(1500)
    s=lab.snapshot()
    text=" ".join(s["lines"])
    value=re.search(r"(\d+(?:[.]\d+)?) *W",text)
    assert s["watts"]==5 and value and abs(float(value[1])-5)<=0.11,(path.name,s['watts'],text)
    return path.name,s["adc"][0],s["watts"],value[1] if value else text[:150]

if __name__=="__main__":
    with ProcessPoolExecutor(5) as pool:
        for row in pool.map(trial,local_packages(ROOT/"firmware").values()):print(*row,flush=True)
