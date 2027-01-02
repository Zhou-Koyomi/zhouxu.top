"""Separate the viewer's synchronous setup from first render. Run after npm run build."""
import argparse
import json
import sys
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"

# These probes only run in this diagnostic page, never in the timed P01 pairs.
PROBE = """
window.trace = [];
window.gpu = {};
window.detailGaps = [];
const mark = name => trace.push([name, Math.round(performance.now()*10)/10]);
window.startDetail = () => {
  let last = performance.now();
  mark('detail');
  function tick() {
    const now = performance.now();
    detailGaps.push(now-last);
    last = now;
    if (rhine.stats().decryption.clarity !== 1) requestAnimationFrame(tick);
    else mark('clear');
  }
  rhine.select(0);
  rhine.detail();
  requestAnimationFrame(tick);
};
document.addEventListener('click', e => {
  if (e.target.closest('.viewer-open')) mark('click');
}, true);
const hidden = Object.getOwnPropertyDescriptor(HTMLElement.prototype, 'hidden');
Object.defineProperty(HTMLElement.prototype, 'hidden', {
  ...hidden, set(value) {
    if (this.matches('.model-viewer') && !value) mark('open');
    if (this.matches('.viewer-loading') && value) mark('model');
    hidden.set.call(this, value);
  }
});
const getContext = HTMLCanvasElement.prototype.getContext;
HTMLCanvasElement.prototype.getContext = function(kind, ...args) {
  if (kind !== 'webgl2' || this.isConnected || !trace.length)
    return getContext.call(this, kind, ...args);
  mark('contextStart');
  const gl = getContext.call(this, kind, ...args);
  mark('contextEnd');
  if (!gl || gl.tracked) return gl;
  gl.tracked = true;
  for (const key of ['Texture','Buffer','Program','Framebuffer','Renderbuffer']) {
    gpu[key] = 0;
    for (const action of ['create','delete']) {
      const name = action+key, orig = gl[name];
      gl[name] = function(...values) {
        const result = orig.apply(this, values);
        if (action==='create' ? result : values[0]) gpu[key]+= action==='create' ? 1 : -1;
        return result;
      };
    }
  }
  return gl;
};
new MutationObserver(records => {
  if (!trace.length || trace.at(-1)[0] !== 'model') return;
  for (const r of records) {
    if (r.target.matches('.model-viewer:not([hidden])') && JSON.parse(r.target.dataset.stats).ready) {
      mark('ready');
      break;
    }
  }
}).observe(document, {subtree:true,attributes:true,attributeFilter:['data-stats']});
"""


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def inspect(page, url, output):
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.add_init_script(PROBE)
    session = page.context.new_cdp_session(page)

    def snapshot():
        session.send("HeapProfiler.collectGarbage")
        return dict(heapBytes=session.send("Runtime.getHeapUsage")["usedSize"],
                    glObjects=page.evaluate("({...gpu})"))

    page.goto(url, wait_until="domcontentloaded")
    page.click(".entry-quick")
    page.wait_for_function("rhine.stats().mode==='archive' && !document.querySelector('#loading')")
    page.context.set_offline(True)
    report = {"build": json.loads((DIST/"pwa-build.json").read_text("utf8"))["version"],
              "archive": snapshot(), "closed": []}
    page.evaluate("startDetail()")
    page.wait_for_function("trace.some(([name])=>name==='clear')")
    report["detailFrames"] = page.evaluate("detailGaps.length")
    report["longestFrameMs"] = page.evaluate("Math.round(Math.max(...detailGaps))")
    report["detail"] = snapshot()
    viewer = page.locator(".model-viewer")
    for index in range(3):
        page.click(".viewer-open")
        page.wait_for_function("n=>trace.filter(([s])=>s==='ready').length===n", arg=index+1)
        page.wait_for_function("document.querySelector('.model-viewer').dataset.transition==='open'")
        page.wait_for_timeout(550)
        if index == 0:
            report["firstOpen"] = snapshot()
            page.mouse.move(42, 630)
            page.screenshot(path=str(output.with_suffix(".png")))
            page.click('[data-viewer="explode"]')
            page.wait_for_function("JSON.parse(document.querySelector('.model-viewer').dataset.stats).spread===1")
            page.screenshot(path=str(output.with_suffix(".parts.png")))
            page.click('[data-viewer="assemble"]')
            page.wait_for_function("JSON.parse(document.querySelector('.model-viewer').dataset.stats).spread===0")
        page.keyboard.press("Escape")
        viewer.wait_for(state="hidden")
        assert page.evaluate("document.activeElement.matches('.viewer-open')")
        report["closed"].append(snapshot())
    report["traceMs"] = page.evaluate("trace")
    assert not errors, errors
    assert viewer.count() == 1
    print(json.dumps(report), flush=True)
    output.write_text(json.dumps(report, indent=2)+"\n", encoding="utf8")


def check_idle(browser, url):
    """Exit before/after idle work, then open a different record offline."""
    for case in ("cancel", "unused", "unsupported", "artwork"):
        page = browser.new_page(viewport=dict(width=390, height=844), is_mobile=True,
                                has_touch=True, service_workers="block")
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        if case == "cancel":
            page.add_init_script("""
              window.requestIdleCallback = cb => { window.idleQueued = true; return 42; };
              window.cancelIdleCallback = id => { if (id===42) window.idleQueued = false; };
            """)
        if case == "unsupported":
            page.add_init_script("delete window.requestIdleCallback")
        page.goto(url, wait_until="domcontentloaded")
        page.tap(".entry-quick")
        page.wait_for_function("rhine.stats().mode==='archive' && !document.querySelector('#loading')")
        page.context.set_offline(True)
        page.evaluate("i=>{rhine.select(i);rhine.detail()}", 8 if case=="artwork" else 0)
        if case == "unused":
            page.wait_for_selector(".model-viewer[hidden]", state="attached")
            page.evaluate("""() => {
              const canvas = document.querySelector('.viewer-canvas canvas');
              canvas.addEventListener('webglcontextlost', () => window.released = true);
            }""")
        elif case == "cancel":
            page.wait_for_function("window.idleQueued")
        else:
            page.wait_for_function("rhine.stats().decryption.clarity===1")
            assert page.locator(".model-viewer").count() == 0
        page.keyboard.press("Escape")
        page.wait_for_function("rhine.stats().mode==='archive' && document.querySelector('#detail-ui').hidden")
        if case == "unused":
            page.wait_for_function("window.released && !document.querySelector('.model-viewer')")
        if case == "cancel":
            assert page.evaluate("window.idleQueued===false")
        page.evaluate("()=>{rhine.select(2);rhine.detail()}")
        page.tap(".viewer-open")
        page.wait_for_function("""() => {
          const v=document.querySelector('.model-viewer:not([hidden])');
          return v && JSON.parse(v.dataset.stats||'{}').ready;
        }""")
        assert "X-003" in page.inner_text("#viewer-file")
        assert page.locator(".model-viewer").count() == 1
        page.tap('[data-viewer="close"]')
        page.wait_for_selector(".model-viewer", state="hidden")
        assert not errors, errors
        print(case, "passed", flush=True)
        page.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT/".tools/viewer-start.json")
    parser.add_argument("--check-idle", action="store_true")
    args = parser.parse_args()
    args.output.parent.mkdir(exist_ok=True, parents=True)
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=str(DIST))) as server, sync_playwright() as pw:
        Thread(target=server.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{server.server_port}/"
        browser = pw.chromium.launch(channel="msedge" if sys.platform=="win32" else None,
                                     headless=True, args=["--enable-unsafe-swiftshader"])
        if args.check_idle:
            check_idle(browser, url)
        else:
            inspect(browser.new_page(viewport=dict(width=1280,height=720),service_workers="block"), url, args.output)
        browser.close()
        server.shutdown()
