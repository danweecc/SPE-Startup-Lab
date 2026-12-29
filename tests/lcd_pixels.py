"""Optional Chromium test. Measure displayed pixels on a checkerboard in each LCD."""
from io import BytesIO
from itertools import groupby
from pathlib import Path
import sys,subprocess
from PIL import Image
from playwright.sync_api import sync_playwright
def check(p,id):
    canvas=p.locator('#'+id)
    p.wait_for_timeout(120)
    canvas.evaluate("""c=>{
        const ctx=c.getContext('2d');
        ctx.fillStyle='black';ctx.fillRect(0,0,240,64);
        ctx.fillStyle='white';
        for(let y=0;y<64;y++)for(let x=y%2;x<240;x+=2)ctx.fillRect(x,y,1,1);
    }""")
    canvas.scroll_into_view_if_needed()
    p.wait_for_timeout(80)
    bounds=canvas.bounding_box()
    d=p.evaluate("window.devicePixelRatio")
    l,t,w,h=[round(bounds[k]*d) for k in ('x','y','width','height')]
    img=Image.open(BytesIO(p.screenshot())).convert('RGB').crop((l-2,t-2,l+w+2,t+h+2))
    def runs(seq):
        return [len(list(g)) for k,g in groupby(seq) if k in ((0,0,0),(255,255,255))]
    x=runs(img.getpixel((i,20)) for i in range(img.width))
    y=runs(img.getpixel((20,i)) for i in range(img.height))
    assert len(x)==240 and len(y)==64 and len(set(x+y))==1,(id,img.size,len(x),len(y),set(x+y),bounds,x[:5],y[:5],x[-5:],y[-5:])
    return x[0]
if __name__=='__main__':
    proc=subprocess.Popen([sys.executable,'-u','web_lab.py','--port','0','--no-open'],cwd=Path(__file__).resolve().parents[1],stdout=subprocess.PIPE,text=True)
    try:
        url=next(line.split()[-1] for line in proc.stdout if 'http://' in line)
        with sync_playwright() as w:
            b=w.chromium.launch()
            for d in (1,1.25,1.5,2):
                p=b.new_page(device_scale_factor=d)
                p.goto(url)
                p.wait_for_selector('#left button')
                p.select_option('#lcdView','exact')
                p.click('[data-tab=compare]')
                for width in (1366,390,1024,1600):
                    p.set_viewport_size(dict(width=width,height=1000))
                    print(d,width,[check(p,k) for k in ('lcd','lcdA','lcdB')])
                p.select_option('#lcdView','smooth')
                p.click('#lcdZoom')
                p.wait_for_timeout(150)
                assert p.locator('#lcdLarge').bounding_box()['width']>1200
                p.keyboard.press('Escape')
                for k in ('lcd','lcdA','lcdB'):
                    assert p.locator('#'+k).evaluate("c=>c.smooth && c.width>0")
                p.close()
            b.close()
    finally:
        proc.terminate()
        proc.wait()
