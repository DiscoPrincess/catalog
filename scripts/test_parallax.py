#!/usr/bin/env python3
"""Exercise actual browser rendering of the scroll-linked photo layers."""
import functools
import http.server
import pathlib
import threading
from playwright.sync_api import sync_playwright

root = pathlib.Path(__file__).resolve().parents[1]
handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(root))
server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
threading.Thread(target=server.serve_forever, daemon=True).start()
url = f"http://127.0.0.1:{server.server_port}/"
read = """(selector) => {
 const panel=document.querySelector(selector);
 const layer=panel.querySelector('.hero-photo,.parallax-frame');
 const image=layer.matches('img')?layer:layer.querySelector('img');
 const rect=panel.getBoundingClientRect(), photo=layer.getBoundingClientRect();
 return {top:rect.top,bottom:rect.bottom,photoTop:photo.top,photoBottom:photo.bottom,
  viewport:document.documentElement.clientHeight,panelHeight:rect.height,photoHeight:photo.height,imageLoaded:image.complete&&image.naturalWidth>0,
  transform:getComputedStyle(layer).transform,scroll:scrollY};
}"""
def settle(page):
    page.evaluate("()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))")
    page.wait_for_timeout(80)
def scroll(page,y):
    page.evaluate("(y)=>window.scrollTo({top:y,behavior:'instant'})", y)
    settle(page)
def check_coverage(state, selector):
    assert state["imageLoaded"], (selector, "image not loaded")
    assert state["photoTop"] <= max(0,state["top"])+2, (selector,"top gap",state)
    assert state["photoBottom"] >= min(state["viewport"],state["bottom"])-2, (selector,"bottom gap",state)
def test_motion(browser, width, height, mobile=False, fallback=False):
    context=browser.new_context(viewport={"width":width,"height":height},reduced_motion="no-preference",is_mobile=mobile,has_touch=mobile)
    page=context.new_page()
    if fallback:
        page.add_init_script("""(() => {
          const supports=CSS.supports.bind(CSS);
          CSS.supports=(...args)=>String(args[0]).startsWith('animation-timeline:')?false:supports(...args);
        })()""")
    page.route("https://**/*",lambda route:route.abort())
    page.goto(url,wait_until="domcontentloaded")
    page.wait_for_selector("html.parallax-enabled")
    is_native=page.locator("html").evaluate("(e)=>e.classList.contains(\'parallax-native\')")
    assert is_native != fallback, ("unexpected animation path", is_native, fallback)
    page.evaluate("()=>document.documentElement.style.scrollBehavior='auto'")
    for selector in (".hero",".parallax-sound",".parallax-rhythm",".parallax-welcome"):
        top=page.locator(selector).evaluate("(e)=>e.getBoundingClientRect().top+scrollY")
        first=max(0,top-100)
        scroll(page,first)
        page.wait_for_function("(s)=>{const e=document.querySelector(s+' img'+(s==='.hero'?'.hero-photo':'.parallax-image'));return e&&e.complete&&e.naturalWidth>0}",arg=selector)
        a=page.evaluate(read,selector)
        check_coverage(a,selector)
        scroll(page,first+180)
        b=page.evaluate(read,selector)
        check_coverage(b,selector)
        travel=abs(b["scroll"]-a["scroll"])
        photo_travel=abs(b["photoTop"]-a["photoTop"])
        assert travel>=170,(selector,"insufficient test scroll",travel)
        assert photo_travel < travel*.78,(selector,"weak parallax",photo_travel,travel)
        print(f"{width}x{height} {selector}: document moved {travel:.0f}px, photo moved {photo_travel:.0f}px")
        # Sample incremental scroll in both directions near entry, center and exit.
        # A continuous linear trajectory has a constant slope and fixed dimensions.
        viewport=b["viewport"]
        panel=b["panelHeight"]
        overscan=(b["photoHeight"]-panel)/2
        expected_rate=1-2*overscan/(viewport+panel)
        for anchor in (max(0,top-viewport+90), max(0,top+(panel-viewport)/2), max(0,top+panel-130)):
            previous=None
            for y in (anchor,anchor+16,anchor+32,anchor+48,anchor+32,anchor+16,anchor):
                scroll(page,y)
                state=page.evaluate(read,selector)
                check_coverage(state,selector)
                assert abs(state["photoHeight"]-b["photoHeight"])<=1.5,(selector,"layer resized",state)
                if previous:
                    delta=state["scroll"]-previous["scroll"]
                    photo_delta=state["photoTop"]-previous["photoTop"]
                    if abs(delta)>1:
                        assert abs(photo_delta+delta*expected_rate)<=4,(selector,"nonlinear jump",photo_delta,delta,expected_rate,state)
                previous=state
        print(f"{width}x{height} {selector}: continuous forward/reverse motion verified ({'CSS' if is_native else 'fallback'})")
    scroll(page,0)
    page.locator("#motion-toggle").click()
    settle(page)
    assert not page.locator("html").evaluate("(e)=>e.classList.contains('parallax-enabled')")
    assert page.locator("#motion-toggle").get_attribute("aria-pressed")=="false"
    page.reload(wait_until="domcontentloaded")
    assert page.locator("#motion-toggle").get_attribute("aria-pressed")=="false"
    context.close()
try:
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=True)
        test_motion(browser,1440,900)
        test_motion(browser,390,844,True)
        test_motion(browser,1440,900,fallback=True)
        page=browser.new_page(viewport={"width":1440,"height":900},reduced_motion="reduce")
        page.route("https://**/*",lambda route:route.abort())
        page.goto(url,wait_until="domcontentloaded")
        assert page.locator("#motion-toggle").get_attribute("aria-pressed")=="false"
        assert not page.locator("html").evaluate("(e)=>e.classList.contains('parallax-enabled')")
        page.locator("#motion-toggle").click()
        assert page.locator("#motion-toggle").get_attribute("aria-pressed")=="true"
        assert page.locator("html").evaluate("(e)=>e.classList.contains('parallax-enabled')")
        browser.close()
    print("Parallax desktop/mobile, continuous-motion, fallback and motion preference checks passed.")
finally:
    server.shutdown()
