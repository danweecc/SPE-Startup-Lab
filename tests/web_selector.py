"""Exercise a configured local library in Chromium."""
from pathlib import Path
import sys,subprocess
from playwright.sync_api import sync_playwright

if __name__=="__main__":
    root=Path(__file__).resolve().parents[1]
    proc=subprocess.Popen([sys.executable,"-u","web_lab.py","--port","0","--no-open","--isolate",*(["--library",sys.argv[1]] if len(sys.argv)>1 else [])],
                          cwd=root,stdout=subprocess.PIPE,text=True)
    try:
        url=next(line.split()[-1] for line in proc.stdout if "http://" in line)
        with sync_playwright() as w:
            browser=w.chromium.launch()
            page=browser.new_page(viewport=dict(width=1440,height=1024))
            errors=[]
            page.on("pageerror",lambda e:errors.append(str(e)))
            page.goto(url)
            page.wait_for_selector("#left button")
            package_count=page.evaluate("packages.length")
            assert 37 <= package_count <= 45
            assert page.locator("#model option").count()==5
            assert page.is_checked("#target") and not page.is_visible("#paChoice")
            assert page.input_value("#lcdView")=="smooth"
            assert page.is_disabled("#model") and not page.is_visible("#applyBoard")
            with page.expect_file_chooser():
                page.click("#upload")
            assert page.locator("#library option").count()==package_count+2
            page.select_option("#library","-1000")
            page.wait_for_selector('[data-key="0"]:enabled')
            assert page.evaluate("last.auto && !last.live && last.family===2")
            assert page.evaluate("last.active.every(n=>n.endsWith('@'+bundle))")
            page.click('[data-key="0"]')
            page.wait_for_selector("#play:enabled")
            assert page.evaluate("last.live")
            assert page.is_disabled('[data-key="0"]')
            for w,h in [(1440,900),(1366,768),(1280,720),(1024,768),(820,820),(390,844),(360,720),(320,568)]:
                page.set_viewport_size(dict(width=w,height=h))
                page.evaluate("window.scrollTo(0,0)")
                page.wait_for_timeout(130)
                if w<900:page.evaluate("frameBench()")
                assert page.evaluate("""()=>{
                    const a=$('lcd').getBoundingClientRect(),b=$('transmit').getBoundingClientRect();
                    return a.top>=0 && a.bottom<b.top && b.bottom<=innerHeight+1 &&
                        b.right<=innerWidth && document.documentElement.scrollWidth<=innerWidth;
                }"""),(w,h)
            page.set_viewport_size(dict(width=1440,height=1024))
            page.select_option("#lcdView","vector")
            page.locator("#lcdVector").filter(has_text="STANDBY").wait_for()
            assert page.is_hidden("#lcd") and page.inner_text("#viewNote")=="Vector active"
            page.select_option("#lcdView","exact")
            assert page.is_visible("#lcd") and page.is_hidden("#lcdVector")
            page.select_option("#lcdView","vector")
            page.click("#unload")
            page.wait_for_selector("#unload:disabled")
            if page.locator('#library option').filter(has_text="13_02_19_B.pk3").count():
                page.select_option("#library",label="1.5K-FA \u00b7 13_02_19_B.pk3")
                page.wait_for_selector('[data-key="0"]:enabled')
                assert page.input_value("#model")=="3" and not page.evaluate("last.live")
                assert not page.locator('#profile option[value="13_02_19_B.pk3"]').count()
                page.click('[data-key="0"]')
                page.wait_for_selector("#play:enabled")
                page.click("#play")
                page.evaluate("async()=>{for(let i=0;i<12;i++)await command('advance',{ms:250})}")
                assert page.evaluate('last.lines.join(" ").includes("Standby")')
                page.click('[data-key="17"]')
                page.evaluate("async()=>{for(let i=0;i<3;i++)await command('advance',{ms:250})}")
                assert page.evaluate('last.lines.join(" ").includes("CAT")')
                page.click("#unload")
                page.wait_for_selector("#unload:disabled")
            name="08_06_26_A_V3.pk2"
            page.select_option("#library",label="1.3K-FA · "+name)
            page.wait_for_selector('[data-key="0"]:enabled')
            assert page.evaluate("!last.live && !last.running && last.ms===0 && !last.words")
            assert page.input_value("#lcdView")=="smooth"
            assert page.locator('#lcdView option[value="vector"]').evaluate("o=>o.disabled")
            assert page.is_disabled("#vectorLayout") and page.is_visible("#lcd")
            assert page.locator("#gain").count()==0
            assert page.locator("#paVersion option").count()==2
            assert not page.is_visible("#applyBoard")
            for width in (1440,390):
                page.set_viewport_size({"width":width,"height":920})
                assert page.evaluate("document.querySelector('.toolbar').scrollWidth<=document.querySelector('.toolbar').clientWidth")
            page.set_viewport_size({"width":1440,"height":1024})
            page.select_option("#paVersion","FCC")
            page.evaluate("async()=>{await queue(async()=>{})}")
            assert page.evaluate("last.paVersion==='FCC'")
            page.click('[data-key="0"]')
            page.wait_for_selector("#play:enabled")
            assert page.input_value("#model")=="2"
            assert page.is_disabled("#paVersion") and page.input_value("#paVersion")=="FCC"
            page.wait_for_timeout(4000)
            print("Stock startup",page.inner_text("#speed"))
            assert "× real time" in page.inner_text("#speed")
            page.click("#transmit")
            page.locator("#transmit").filter(has_text="Release").wait_for()
            assert page.evaluate("last.enabled && last.ptt===1")
            page.fill("#freq","")
            page.click("#transmit")
            page.locator("#transmit").filter(has_text="Transmit").wait_for()
            assert page.evaluate("!last.enabled && !last.ptt")
            assert page.is_checked("#rf") and page.is_checked("#ptt")
            page.fill("#freq","7.140")
            page.uncheck("#rf")
            page.click("#transmit")
            page.locator("#transmit").filter(has_text="Release").wait_for()
            assert page.evaluate("!last.enabled && last.ptt===1")
            page.click("#transmit")
            page.locator("#transmit").filter(has_text="Transmit").wait_for()
            assert not page.is_checked("#rf") and page.is_checked("#ptt")
            page.click("#play")
            page.locator("#speed").filter(has_text="Paused").wait_for()
            page.uncheck("#target")
            page.select_option("#model","1")
            assert page.evaluate("last.family===2")
            page.on("dialog",lambda d:d.accept())
            page.click("#applyBoard")
            page.wait_for_selector("#targetInfo:visible")
            assert page.input_value("#model")=="1"
            assert page.evaluate("last.wiring==='2K-FA'&&last.active[0].endsWith('.pk2')")
            page.check("#target")
            page.click("#applyBoard")
            page.wait_for_selector("#targetInfo",state="hidden")
            assert page.input_value("#model")=="2"
            page.uncheck("#target")
            page.click("#unload")
            page.wait_for_selector("#unload:disabled")
            assert page.locator("#library option").count()==package_count+2
            page.select_option("#model","5")
            assert not page.is_visible("#panelStyle")
            assert page.inner_text("#mark")=="TAURUS"
            assert page.locator(".bezel").evaluate("e=>getComputedStyle(e).outlineColor")=="rgb(0, 133, 94)"
            assert page.locator("#left .keys").evaluate("e=>getComputedStyle(e).borderColor")=="rgb(0, 133, 94)"
            page.select_option("#model","4")
            assert page.locator("#left .keyFrame").evaluate("e=>getComputedStyle(e).borderColor")=="rgb(214, 185, 51)"
            assert page.locator(".ldmos").is_visible()
            assert page.locator(".bezel").evaluate("e=>getComputedStyle(e).outlineColor")=="rgb(214, 185, 51)"
            page.select_option("#model","3")
            assert not page.locator(".ldmos").is_visible()
            assert page.locator("#left .keys").evaluate("e=>getComputedStyle(e).borderColor")=="rgb(80, 118, 150)"
            assert page.locator(".bezel").evaluate("e=>getComputedStyle(e).borderColor")=="rgb(80, 118, 150)"
            assert not page.is_visible("#panelStyle")
            assert page.inner_text("#name")=="Expert 1.5K-FA"
            page.select_option("#model","1")
            for side,expected in (("left",[1,4,5,6,2,3,7,8,9]),("right",[12,15,16,0,11,14,17,10,13])):
                assert page.locator("#"+side+" button").evaluate_all("xs=>xs.map(b=>+b.dataset.key)")==expected
            for width in (1440,390):
                page.set_viewport_size({"width":width,"height":920})
                assert page.evaluate("""()=>{
                  const rect=s=>document.querySelector(s).getBoundingClientRect();
                  return rect('[data-key="9"]').left>rect('#left .leds').right &&
                    rect('[data-key="13"]').right<rect('#right .leds').left;
                }""")
            assert not errors,errors
            print(f"Five models, {package_count} packages, two matching modes, automatic load, manual reload and unload passed")
            browser.close()
    finally:
        proc.terminate()
        proc.wait()
