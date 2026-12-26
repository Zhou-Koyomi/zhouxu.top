"""Measure cold/warm loads and offline viewer transitions against the built site."""
import argparse
import json
import platform
import statistics
import sys
from datetime import datetime, timezone
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from importlib.metadata import version
from pathlib import Path
from threading import Thread
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
VIEWS = {"desktop": (1280, 720), "mobile": (390, 844)}
CASES = ("X-001", "X-009", "X-001")
METRICS = ("fcpMs", "entryMs", "artPreviewMs", "artClearMs", "firstViewerMs",
           "artViewerMs", "repeatViewerMs")


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def end_headers(self):
        # Use a stable URL and fresh HTTP cache entries within each pair.
        self.send_header("Cache-Control", "no-cache" if self.path == "/" else "public, max-age=3600")
        super().end_headers()


# Measure in the page clock. A viewer can retain the last frame's dataset
# after closing. Only accept a fresh render after this particular click.
OBSERVE = """
window.bench = {};
new MutationObserver(records => {
  const b = window.bench;
  if (!b.entry && document.querySelector('#loading[data-entry=waiting] .entry-quick:enabled'))
    b.entry = performance.now();
  if (b.start && !b.viewer) {
    for (const change of records) {
      if (change.attributeName !== 'data-stats' ||
          !change.target.matches('.model-viewer:not([hidden])')) continue;
      if (JSON.parse(change.target.dataset.stats).ready &&
          change.target.querySelector('.viewer-loading').hidden) {
        b.viewer = performance.now() - b.start;
        break;
      }
    }
  }
}).observe(document, {subtree:true, attributes:true, attributeFilter:['data-entry','disabled','data-stats']});
document.addEventListener('click', e => {
  if (e.target.closest('.viewer-open')) {
    bench.start = performance.now();
    bench.viewer = null;
  }
}, true);
"""


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def sample(context, base, ids, row):
    page = context.new_page()
    page.set_default_timeout(20000)
    page.add_init_script(OBSERVE)
    requests, errors = [], []
    page.on("pageerror", lambda exc: errors.append(str(exc)))

    def track(request):
        path = urlsplit(request.url).path
        if ".glb" in path:
            requests.append(path)

    page.on("request", track)
    try:
        row["step"] = "startup"
        page.goto(base, wait_until="domcontentloaded")
        page.wait_for_function("bench.entry && performance.getEntriesByName('first-contentful-paint').length")
        row.update(page.evaluate("""() => {
          const models = performance.getEntriesByType('resource').filter(r => r.name.includes('.glb'));
          return {fcpMs: performance.getEntriesByName('first-contentful-paint')[0].startTime,
                  entryMs: bench.entry, modelTransferBytes: models.reduce((n,r)=> n+r.transferSize,0)};
        }"""))
        require(len(requests) == 1, "Expected exactly one startup model request")
        initial = len(requests)
        row["model"] = requests[0].split("/")[-1]
        page.click(".entry-quick")
        page.wait_for_function("rhine.stats().mode === 'archive' && !document.querySelector('#loading')")
        context.set_offline(True)
        require(page.evaluate("!navigator.onLine"), "Offline mode failed")
        for record, metric in zip(CASES, METRICS[-3:]):
            row["step"] = metric
            # Wait for the previous camera transition to settle. Otherwise a
            # near-immediate reopen can count the previous detail's opacity.
            page.wait_for_function("rhine.stats().cameraDetail < 0.01 && document.querySelector('#detail-ui').hidden")
            page.evaluate("""index => {
                bench.frame = rhine.stats().renderedFrames;
                bench.open = performance.now();
                rhine.select(index);
                rhine.detail();
            }""", ids[record])
            preview = page.wait_for_function("""id => {
              const s = rhine.stats();
              return s.mode === 'detail' && s.selected === id && s.renderedFrames > bench.frame &&
                (id !== 'X-009' || s.artwork?.recordId === id) &&
                Number(document.querySelector('#detail-content').style.opacity) >= 0.95 &&
                (performance.now() - bench.open);
            }""", arg=record)
            clear = page.wait_for_function("rhine.stats().decryption.clarity === 1 && (performance.now() - bench.open)")
            if record == "X-009":
                row["artPreviewMs"] = preview.json_value()
                row["artClearMs"] = clear.json_value()
            page.click(".viewer-open")
            page.wait_for_function("bench.viewer > 0")
            row[metric] = page.evaluate("bench.viewer")
            require(record in page.inner_text("#viewer-file"), "Wrong model label")
            for action, target in (("explode", 1), ("assemble", 0)):
                row["step"] = metric + "/" + action
                page.click(f'[data-viewer="{action}"]')
                page.wait_for_function("""target => {
                    const s = JSON.parse(document.querySelector('.model-viewer').dataset.stats);
                    return s.ready && s.target === target && s.parts.length === 6 &&
                      Math.abs(s.spread - target) < 0.01;
                }""", arg=target)
            page.click('[data-viewer="close"]')
            page.wait_for_selector(".model-viewer", state="hidden")
            page.keyboard.press("Escape")
            page.wait_for_function("rhine.stats().mode === 'archive'")
        row["extraModels"] = len(requests) - initial
        require(row["extraModels"] == 0, "Unexpected viewer model requests")
        require(not errors, " | ".join(errors))
        row["step"] = "passed"
    finally:
        page.close()
        context.set_offline(False)


def summarize(rows):
    summary = {}
    for view in VIEWS:
        for cache in ("cold", "warm"):
            group = [r for r in rows if r["view"] == view and r["cache"] == cache]
            ok = [r for r in group if r["step"] == "passed"]
            result = {"passed": len(ok), "failed": len(group)-len(ok)}
            if ok:
                result.update({key: statistics.median(r[key] for r in ok) for key in METRICS})
            summary[view + "/" + cache] = result
    return summary


def run(args, base):
    records = json.loads((ROOT / "content/archives.json").read_text("utf8"))["records"]
    ids = {r["id"]: i for i, r in enumerate(records) if not r.get("draft")}
    rows = []
    report = {"createdUTC": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "build": json.loads((DIST / "pwa-build.json").read_text("utf8"))["version"],
              "platform": platform.system(), "playwright": version("playwright"),
              "network": "loopback, unthrottled; offline after entry; service workers blocked",
              "views": VIEWS, "sequence": CASES, "pairs": args.pairs, "samples": rows}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        for view, (width, height) in VIEWS.items():
            for pair in range(1, args.pairs+1):
                browser = pw.chromium.launch(channel=args.channel, headless=True,
                                             args=["--enable-unsafe-swiftshader"])
                report["browser"] = (args.channel or "chromium") + " " + browser.version
                context = browser.new_context(viewport={"width": width, "height": height},
                                              is_mobile=view=="mobile", has_touch=view=="mobile",
                                              device_scale_factor=1, service_workers="block")
                for cache in ("cold","warm"):
                    row = dict(view=view, cache=cache, pair=pair, step="starting")
                    try:
                        sample(context, base, ids, row)
                        if cache == "warm":
                            require(row["modelTransferBytes"] == 0, "Warm model was downloaded again")
                        else:
                            require(row["modelTransferBytes"] > 0, "No cold model transfer recorded")
                    except Exception as exc:
                        row["error"] = str(exc)[:450]
                        if row["step"] == "passed":
                            row["step"] = "cache"
                    rows.append({k: round(v, 1) if isinstance(v, float) else v for k,v in row.items()})
                    report["medians"] = summarize(rows)
                    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
                    print(rows[-1], flush=True)
                    if args.fail_fast and "error" in row:
                        browser.close()
                        return 1
                context.close()
                browser.close()
    print(report["medians"])
    return int(any("error" in r for r in rows))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pairs", type=int, default=3)
    parser.add_argument("--channel", default="msedge" if sys.platform=="win32" else None)
    parser.add_argument("--output", type=Path, default=ROOT/".tools/loading.json")
    parser.add_argument("--fail-fast", action="store_true")
    args = parser.parse_args()
    if args.pairs < 1 or not (DIST/"pwa-build.json").is_file():
        parser.error("Run npm run build first and use a positive --pairs value")
    with ThreadingHTTPServer(("127.0.0.1",0), partial(Handler,directory=str(DIST))) as server:
        Thread(target=server.serve_forever,daemon=True).start()
        try:
            sys.exit(run(args, f"http://127.0.0.1:{server.server_port}/"))
        finally:
            server.shutdown()
