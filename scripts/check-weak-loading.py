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


class H(SimpleHTTPRequestHandler):
    fail_audio = True
    hold_model = False
    hold_art = False
    seen = collections.Counter()

    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header(
            "Cache-Control",
            "no-store" if self.path.startswith("/audio/") else "public,max-age=3600",
        )
        super().end_headers()

    def do_GET(self):
        H.seen[self.path] += 1
        if self.path.startswith("/audio/") and H.fail_audio:
            self.send_response(503)
            self.end_headers()
            return
        if (H.hold_model and ".glb.gz" in self.path) or (
            H.hold_art and "/works/display/X-009.webp" in self.path
        ):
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
        H.hold_model = True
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
        print("display image replaced thumbnail after delay", flush=True)
        c.close()
        b.close()
    s.shutdown()
