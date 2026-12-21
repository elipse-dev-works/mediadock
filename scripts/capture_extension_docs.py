"""Capture MediaDock's real extension UI with deterministic demo media.

Requires Playwright Chromium. The demo page and API responses are local test
fixtures, so this script never reads browser cookies or starts downloads.
"""

import shutil
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
EXTENSION = ROOT / "extension"
DOCS = ROOT / "docs"
DEMO_URL = "https://www.youtube.com/watch?v=mediadock-demo"
CSS_URL = "https://extension.mediadock.test/ui/menu.css"
COVER_URL = "https://media.mediadock.test/cover.svg"

DEMO_COVER = """<svg xmlns="http://www.w3.org/2000/svg" width="640" height="360" viewBox="0 0 640 360">
<defs><linearGradient id="g"><stop stop-color="#152414"/><stop offset="1" stop-color="#6d943c"/></linearGradient></defs>
<rect width="640" height="360" fill="url(#g)"/><circle cx="500" cy="80" r="180" fill="#cbf86a" opacity=".16"/>
<path d="M100 245 250 85l110 120 65-70 120 110" fill="none" stroke="#cbf86a" stroke-width="15" stroke-linecap="round"/>
<text x="40" y="320" fill="#eff9df" font-family="Arial" font-size="36" font-weight="bold">MediaDock demo media</text></svg>"""

FAKE_BROWSER = """(() => {
  const api = window.chrome || {};
  Object.assign(api, {
    runtime: {
      lastError: null,
      getURL: path => 'https://extension.mediadock.test/' + path,
      sendMessage: (message, callback) => {
        if (message.action === 'info') callback({ok: true, data: {
          status: 'ready', title: 'MediaDock demo media', thumbnail: 'https://media.mediadock.test/cover.svg',
          duration: 195, resolutions: [2160, 1080, 720, 480],
          modes: {video_audio: true, video_only: true, audio_only: true}, playlist: null
        }});
        else if (message.action === 'download') callback({ok: true, data: {status: 'queued', jobs: [{id: 'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa'}]}});
        else callback({ok: true, data: {id: 'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa', status: 'downloading', percent: 42, speed: '1.8 MiB/s'}});
      }
    },
    tabs: {query: (_query, callback) => callback([{id: 1, url: 'https://www.youtube.com/watch?v=mediadock-demo'}])}
  });
  window.chrome = api;
})();"""


def capture():
    from playwright.sync_api import sync_playwright

    DOCS.mkdir(exist_ok=True)
    with sync_playwright() as playwright:
        system_browser = next((candidate for name in ("google-chrome", "chromium", "chromium-browser")
                               if (candidate := shutil.which(name))), None)
        if system_browser:
            browser = playwright.chromium.launch(headless=True, executable_path=system_browser)
        elif Path(playwright.chromium.executable_path).is_file():
            browser = playwright.chromium.launch(headless=True)
        else:
            raise RuntimeError("No Chromium browser found. Run `python3 -m playwright install chromium` and retry.")
        context = browser.new_context(viewport={"width": 1280, "height": 800}, locale="en-US", device_scale_factor=1)
        context.add_init_script(FAKE_BROWSER)
        context.route(CSS_URL, lambda route: route.fulfill(content_type="text/css", body=(EXTENSION / "ui/menu.css").read_text()))
        context.route(COVER_URL, lambda route: route.fulfill(content_type="image/svg+xml", body=DEMO_COVER))
        context.route(DEMO_URL, lambda route: route.fulfill(content_type="text/html; charset=utf-8", body="""<!doctype html><html><head><meta charset="utf-8"><title>MediaDock demo page</title>
<style>body{margin:0;color:#eee;background:#101510;font:16px Arial}header{height:62px;padding:0 36px;display:flex;align-items:center;border-bottom:1px solid #293428;font-weight:bold}
main{max-width:1100px;margin:28px auto}video{display:block;width:100%;height:480px;background:linear-gradient(125deg,#142414,#3d5b28);border-radius:12px}
h1{font-size:22px}#top-level-buttons-computed{display:flex;align-items:center;gap:10px}.demo-action{padding:10px 18px;background:#293528;border-radius:22px}</style></head>
<body><header>MediaDock · browser extension demo</header><main><video></video><ytd-watch-metadata><h1>MediaDock demo media</h1>
<div id="top-level-buttons-computed"><span class="demo-action">♡ Like</span><span class="demo-action">↗ Share</span></div></ytd-watch-metadata></main></body></html>"""))

        page = context.new_page()
        page_errors = []
        page.on("pageerror", lambda error: page_errors.append(str(error)))
        page.goto(DEMO_URL, wait_until="domcontentloaded")
        page.add_script_tag(path=str(EXTENSION / "ui/menu.js"))
        page.add_script_tag(path=str(EXTENSION / "content/content.js"))
        try:
            page.locator(".md-launcher-host button").click(timeout=5000)
        except Exception as exc:
            details = "; ".join(page_errors) or "no page JavaScript errors captured"
            raise RuntimeError(f"MediaDock launcher did not appear: {details}") from exc
        page.locator(".md-popover-host .md-preview:not([hidden])").wait_for()
        page.locator(".md-popover-host .md-quality").select_option("1080")
        page.screenshot(path=str(DOCS / "extension-button.png"))

        popup = context.new_page()
        popup.set_viewport_size({"width": 360, "height": 430})
        popup.goto((EXTENSION / "popup/popup.html").as_uri(), wait_until="domcontentloaded")
        popup.locator(".md-preview:not([hidden])").wait_for()
        popup.locator(".md-quality").select_option("720")
        popup.screenshot(path=str(DOCS / "extension-popup.png"))
        browser.close()
    for name in ("extension-button.png", "extension-popup.png"):
        path = DOCS / name
        print(f"{path.relative_to(ROOT)}: {path.stat().st_size // 1024} KiB")


if __name__ == "__main__":
    capture()
