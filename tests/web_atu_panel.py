"""One visible SPE-dash receiver fed by the actual timed AUTO UART stream."""
from web_atu_stress import ROOT,run
from playwright.sync_api import sync_playwright
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from threading import Thread
from functools import partial
from contextlib import ExitStack
from base64 import b64encode
import csv,sys

class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args):pass

def trial(seconds,out):
    public=ROOT.parent/"SPE-dash"/"public"
    assert (public/"panel.html").exists(),"Expected sibling SPE-dash/public/panel.html"
    name="08_06_26_A_V3.pk2"
    with ThreadingHTTPServer(("127.0.0.1",0),partial(Quiet,directory=str(public))) as server,sync_playwright() as w,ExitStack() as cleanup:
        Thread(target=server.serve_forever,daemon=True).start()
        cleanup.callback(server.shutdown)
        browser=w.chromium.launch()
        base=f"http://127.0.0.1:{server.server_port}"
        opener=browser.new_page()
        opener.goto(base+"/panel.html")
        errors=[]
        with opener.expect_popup() as target:
            opener.evaluate("()=>{window.panel=window.open('/panel.html#'+encodeURIComponent(location.origin))}")
        page=target.value
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.wait_for_load_state()
        page.evaluate("""()=>{
          const paint=window.vectorPanel;
          window.painted=0;
          window.modes={};
          window.vectorPanel=(canvas,s,...args)=>{
            paint(canvas,s,...args);
            painted++;
            const mode=s.operating.mode;
            modes[mode]=(modes[mode]||0)+1;
          };
        }""")
        def deliver(data):
            opener.evaluate("sp=>panel.postMessage({sp,family:2},location.origin)",b64encode(data).decode())
        rows=[]
        for mask in (0,3):
            page.evaluate("()=>{painted=0;modes={}}")
            at=int(rows[0]["inject_ms"]*2) if mask else None
            row=run(name,seconds,mask,at,receiver=deliver)
            page.wait_for_timeout(150)
            row["renders"],modes=page.evaluate("[painted,modes]")
            row["tuning_renders"]=modes.get("4",0)
            row["fault_renders"]=modes.get("6",0)
            assert not errors and row["renders"]==row["frames"] and row["tuning_renders"]>0,(errors,row)
            if mask:assert row["fault_renders"]>0 and "FAULT" in page.text_content("#panelVector")
            print(row,flush=True)
            rows.append(row)
        browser.close()
    with open(out,"w",newline="") as fp:
        writer=csv.DictWriter(fp,fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)

if __name__=="__main__":trial(int(sys.argv[1]),sys.argv[2])
