"""Regression test for weak-network audio retries and static gallery independence."""

from playwright.sync_api import sync_playwright
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from threading import Thread
from pathlib import Path
from functools import partial
import collections
import json
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
records = json.loads((ROOT / "content/archives.json").read_text("utf-8"))["records"]
EXPECTED_WORKS = sum(
    not r.get("draft") and r["category"] == "\u89c6\u89c9\u4f5c\u54c1" for r in records
)
INSTALL_FILE = "/archives/ZHOUXU-X-003.txt"
ART_FILE = "/works/display/X-009.webp"


class H(SimpleHTTPRequestHandler):
    fail_audio = True
    hold_model = 0
    hold_art = False
    fail_install = False
    seen = collections.Counter()

    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header(
            "Cache-Control",
            "no-store" if self.path.startswith("/audio/") or self.path == INSTALL_FILE
            else "public,max-age=3600",
        )
        super().end_headers()

    def do_GET(self):
        H.seen[self.path] += 1
        if (self.path.startswith("/audio/") and H.fail_audio) or (
            self.path == INSTALL_FILE and H.fail_install
        ):
            self.send_response(503)
            self.end_headers()
            return
        if H.hold_model and ".glb.gz" in self.path:
            time.sleep(H.hold_model)
        if H.hold_art and self.path == ART_FILE:
            time.sleep(20)
        try:
            super().do_GET()
        except (ConnectionAbortedError, ConnectionResetError, BrokenPipeError):
            pass


def check(cond, msg):
    if not cond:
        raise RuntimeError(msg)


with ThreadingHTTPServer(
    ("127.0.0.1", 0),
    partial(H, directory=str(ROOT / "dist")),
) as s:
    Thread(target=s.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{s.server_port}/"
    with sync_playwright() as pw:
        b = pw.chromium.launch(
            channel="msedge" if sys.platform == "win32" else None,
            headless=True,
            args=["--enable-unsafe-swiftshader", "--mute-audio"],
        )
        c = b.new_context(
            viewport={"width": 1280, "height": 720}, service_workers="block"
        )
        p = c.new_page()
        counts = collections.Counter()
        p.on(
            "request",
            lambda r: (
                counts.update([r.url.split("/")[-1]]) if "/audio/" in r.url else None
            ),
        )
        p.goto(base, wait_until="domcontentloaded")
        p.wait_for_selector(".entry-quick:enabled", timeout=45000)
        p.click(".entry-quick")
        p.wait_for_function(
            "rhine.stats().mode === 'archive' && !document.querySelector('#loading')",
            timeout=30000,
        )
        p.wait_for_timeout(500)
        before = sum(counts.values())
        for i in range(6):
            p.keyboard.press("ArrowRight")
            p.wait_for_timeout(350)
        after = sum(counts.values())
        print("503 before", before, "after six key presses", after, flush=True)
        check(before == 1 and after == 1, "Repeated 503 requests")
        c.set_offline(True)
        start = time.monotonic()
        while time.monotonic() - start < 30:
            p.keyboard.press("ArrowRight")
            p.wait_for_timeout(1000)
        offline = sum(counts.values()) - after
        print("offline 30s audio attempts", offline, flush=True)
        check(offline <= 4, "Offline requests unbounded")
        H.fail_audio = False
        c.set_offline(False)
        p.wait_for_function(
            "rhine.stats().audio.loaded && rhine.stats().audio.tracks===3",
            timeout=20000,
        )
        print(
            "online recovery:",
            dict(counts),
            "music loaded and 3 tracks ready",
            flush=True,
        )
        c.close()
        # Arrow keys in the previous context may have selected X-009.
        H.seen.clear()
        H.hold_model = 20
        H.hold_art = True
        c = b.new_context(
            viewport={"width": 1280, "height": 720}, service_workers="block"
        )
        p = c.new_page()
        initial_models = sum(v for k, v in H.seen.items() if ".glb.gz" in k)
        p.goto(base, wait_until="domcontentloaded", timeout=45000)
        for _ in range(30):
            if sum(v for k, v in H.seen.items() if ".glb.gz" in k) > initial_models:
                break
            p.wait_for_timeout(100)
        check(
            sum(v for k, v in H.seen.items() if ".glb.gz" in k) > initial_models,
            "Model request not observed",
        )
        start = time.monotonic()
        p.locator('a[href="/gallery/"]').first.click(timeout=10000)
        p.wait_for_selector("#X-009 img")
        print(
            "gallery navigation sec",
            round(time.monotonic() - start, 2),
            "cards",
            p.locator("details").count(),
            flush=True,
        )
        check(p.locator("details").count() == EXPECTED_WORKS, "Gallery unavailable")
        check(H.seen[ART_FILE] == 0, "Gallery prefetched the display image")
        p.locator("#X-009 summary").click()
        p.wait_for_selector('#X-009 a[href="/works/X-009.jpg"]', state="visible")
        check(
            p.locator("#X-009 img").evaluate(
                '(i)=>i.complete && i.naturalWidth>0 && i.src.startsWith("data:")'
            ),
            "Missing inline thumbnail while display image delayed",
        )
        print("large image delayed: thumbnail and original link available", flush=True)
        p.wait_for_function(
            '!document.querySelector("#X-009 img").dataset.display', timeout=25000
        )
        check(H.seen[ART_FILE] == 1, "Duplicate gallery image request")
        print("gallery display image replaced thumbnail after 20s, requests: 1", flush=True)
        c.close()

        # Keep the compressed transfer pending past the 30 s timeout. Only one
        # fallback GLB should be needed, even when the display image is slow.
        H.hold_model = 36
        H.seen.clear()
        c = b.new_context(service_workers="block")
        p = c.new_page()
        # A decoded image can be marked sharp even if WebGL rejects its upload
        # into the immutable, preview-sized texture. Check the allocation too.
        p.add_init_script("""(() => {
          const proto = WebGL2RenderingContext.prototype;
          const storage = proto.texStorage2D, upload = proto.texSubImage2D;
          const sizes = new WeakMap();
          proto.texStorage2D = function(...args) {
            if (args[0] === this.TEXTURE_2D)
              sizes.set(this.getParameter(this.TEXTURE_BINDING_2D), args.slice(3, 5));
            return storage.apply(this, args);
          };
          proto.texSubImage2D = function(...args) {
            const img = args.at(-1);
            if (img instanceof HTMLImageElement && img.src.startsWith('blob:') &&
                img.naturalHeight > 224 && img.naturalWidth < img.naturalHeight) {
              window.printUpload = {
                allocated: sizes.get(this.getParameter(this.TEXTURE_BINDING_2D)),
                image: [img.naturalWidth, img.naturalHeight]
              };
            }
            return upload.apply(this, args);
          };
        })()""")
        p.goto(base, wait_until="domcontentloaded")
        p.click(".entry-quick", timeout=55000)
        p.wait_for_function("rhine.stats().mode==='archive' && !document.querySelector('#loading')")
        for suffix in (".glb.gz", ".glb"):
            total = sum(n for path,n in H.seen.items() if path.endswith(suffix))
            check(total == 1, f"Expected one {suffix} request, got {total}")
        print("model timeout: 1 compressed request, 1 fallback", flush=True)
        p.evaluate("i=>{rhine.select(i);rhine.detail()}", next(
            i for i,r in enumerate(records) if r["id"] == "X-009"
        ))
        p.wait_for_function("""()=>{const s=rhine.stats(); return s.mode==='detail'
          && s.artwork?.recordId==='X-009' && !s.artwork.sharp
          && s.decryption.clarity===1}""", timeout=18000)
        check(p.locator(".download-button").is_visible(), "Missing original link")
        p.wait_for_function("rhine.stats().artwork?.sharp", timeout=26000)
        p.wait_for_function("!!window.printUpload", timeout=5000)
        upload = p.evaluate("window.printUpload")
        check(upload.get("allocated") == upload["image"], f"Wrong texture size: {upload}")
        check(H.seen[ART_FILE] == 1, "Expected a single detail image request")
        print("detail: preview and original link, then sharp after 20s, requests: 1", flush=True)
        c.close()

        # Real service worker, empty profile. A failed install must discard the
        # partial cache and a manual retry must work on the same page.
        H.hold_model = 0
        H.hold_art = False
        H.fail_install = True
        H.seen.clear()
        c = b.new_context(service_workers="allow")
        p = c.new_page()
        p.goto(base, wait_until="domcontentloaded")
        p.click(".entry-quick")
        p.click('[data-action="settings"]')
        retry = p.locator('[data-pwa-action="retry"]')
        retry.wait_for(timeout=45000)
        check(H.seen[INSTALL_FILE] == 1, "Missing initial failed download")
        check(not p.evaluate("caches.keys()"), "Partial offline copy leaked")
        H.fail_install = False
        retry.click()
        p.wait_for_function("""document.documentElement.dataset.offlineReady==='true'
          && !!navigator.serviceWorker.controller""", timeout=35000)
        check(H.seen[INSTALL_FILE] == 2, "Retry should fetch the failed file once")
        check(len(p.evaluate("caches.keys()")) == 1, "Expected one complete cache")
        c.set_offline(True)
        p.reload(wait_until="domcontentloaded")
        p.wait_for_selector(".entry-quick:enabled", timeout=30000)
        check(p.evaluate("async path=>(await fetch(path)).ok", INSTALL_FILE), "Offline TXT missing")
        print("PWA: 503, no partial cache, 1 retry, offline reload and TXT OK", flush=True)
        c.close()
        b.close()
    s.shutdown()
