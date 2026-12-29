"""Check bezel fit at fractional and integer scale factors in Chromium."""
from pathlib import Path
import sys,subprocess
from playwright.sync_api import sync_playwright

if __name__=="__main__":
    root=Path(__file__).resolve().parents[1]
    proc=subprocess.Popen([sys.executable,"-u","web_lab.py","--port","0","--no-open","--isolate"],
                          cwd=root,stdout=subprocess.PIPE,text=True)
    try:
        url=next(line.split()[-1] for line in proc.stdout if "http://" in line)
        with sync_playwright() as w:
            browser=w.chromium.launch()
            count=0
            for ratio in (1,1.25,1.5,2,3):
                page=browser.new_page(device_scale_factor=ratio)
                page.goto(url)
                page.wait_for_selector("#left button")
                for width in (375,620,768,1024,1366,1440,1920):
                    page.set_viewport_size(dict(width=width,height=900))
                    for family,finish in [(1,""),(2,"silver"),(2,"classic"),(3,""),(4,""),(5,"")]:
                        result=page.evaluate("""([family,finish])=>{
                          const panel=$("case"),c=$("lcd"),b=c.parentElement;
                          panel.dataset.family=family;
                          panel.dataset.finish=finish;
                          sizeLCD(c);
                          return [b.scrollWidth-b.clientWidth,b.scrollHeight-b.clientHeight,c.width,c.dot*240];
                        }""",[family,finish])
                        assert result[0]==result[1]==0 and result[2]>=result[3],(width,ratio,family,result)
                        count+=1
                page.close()
            print(count,"Smooth LCD fits")
            browser.close()
    finally:
        proc.terminate()
        proc.wait()
