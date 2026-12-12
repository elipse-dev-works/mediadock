"""Capture real MediaDock UI screenshots and a short demo GIF.

Run on a desktop host with Playwright and a Chromium browser available:
    python scripts/capture_docs.py

The server uses an isolated temporary config, queue, and download folder. No
existing browser cookies or personal downloads are used by the demo server.
"""

import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
DEFAULT_URL = "https://www.youtube.com/watch?v=aqz-KE-bpKQ"


def free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def wait_for_server(server, base_url):
    for _ in range(100):
        if server.poll() is not None:
            raise RuntimeError("Demo server exited before becoming ready.")
        try:
            with urllib.request.urlopen(base_url + "/api/health", timeout=1) as response:
                if response.status == 200:
                    return
        except Exception:
            time.sleep(0.2)
    raise TimeoutError("Demo server did not start within 20 seconds.")


def gif_from_frames(frame_dir, output):
    binary = shutil.which("ffmpeg") or str(ROOT / "bin" / ("ffmpeg.exe" if os.name == "nt" else "ffmpeg"))
    if not Path(binary).is_file() and not shutil.which(binary):
        raise RuntimeError("FFmpeg is required to build docs/demo.gif.")
    for width, fps in ((960, 8), (900, 8), (900, 6)):
        filters = (f"fps={fps},scale={width}:-1:flags=lanczos,split[a][b];"
                   "[a]palettegen=stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=5")
        command = [binary, "-y", "-loglevel", "error", "-framerate", "8", "-i", str(frame_dir / "frame_%03d.png"),
                   "-filter_complex", filters, "-loop", "0", str(output)]
        subprocess.run(command, check=True)
        if output.stat().st_size <= 8_000_000:
            return
    raise RuntimeError(f"Demo GIF is {output.stat().st_size / 1_000_000:.1f} MB; trim captured frames.")


def capture(url):
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RuntimeError("Install Playwright first: python -m pip install playwright && python -m playwright install chromium") from exc

    venv_python = ROOT / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not venv_python.is_file():
        raise RuntimeError("Install MediaDock first with start.sh or start.bat.")
    DOCS.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="mediadock-docs-") as temporary:
        temp = Path(temporary)
        (temp / "config.json").write_text(json.dumps({
            "download_dir": str(temp / "downloads"),
            "speed_limit_mbps": 0.5,
            "concurrent_downloads": 1,
        }), encoding="utf-8")
        port = free_port()
        base_url = f"http://127.0.0.1:{port}"
        env = {**os.environ, "MEDIADOCK_CONFIG_FILE": str(temp / "config.json"),
               "MEDIADOCK_DATA_DIR": str(temp / "data"), "MEDIADOCK_DOWNLOAD_DIR": str(temp / "downloads")}
        with (temp / "server.log").open("w", encoding="utf-8") as log:
            server = subprocess.Popen([str(venv_python), "-m", "uvicorn", "app:app", "--host", "127.0.0.1",
                                       "--port", str(port)], cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
            try:
                wait_for_server(server, base_url)
                with sync_playwright() as playwright:
                    browser = playwright.chromium.launch(headless=True)
                    context = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
                    context.add_init_script("localStorage.setItem('mediadock.language','en'); localStorage.setItem('mediadock.theme','dark');")
                    page = context.new_page()
                    page.goto(base_url, wait_until="domcontentloaded")
                    page.locator("#inspectButton:not([disabled])").wait_for(timeout=15000)
                    page.screenshot(path=str(DOCS / "preview-dark.png"))

                    frames = temp / "frames"
                    frames.mkdir()
                    frame_number = 0

                    def frame():
                        nonlocal frame_number
                        page.screenshot(path=str(frames / f"frame_{frame_number:03d}.png"))
                        frame_number += 1

                    frame()
                    page.locator("#themeSelect").select_option("light")
                    page.locator("#urls").fill(url)
                    frame()
                    page.locator("#inspectButton").click()
                    page.locator("#preview:not(.hidden)").wait_for(timeout=90000)
                    page.wait_for_function("document.querySelector('#resolution').options.length > 1", timeout=90000)
                    page.wait_for_function("document.querySelector('#thumb').complete && document.querySelector('#thumb').naturalWidth > 0", timeout=30000)
                    resolutions = page.locator("#resolution option:not([disabled])").evaluate_all(
                        "items => items.map(item => Number(item.value)).filter(Boolean)")
                    if not resolutions:
                        raise RuntimeError("The demo video did not return any video resolutions.")
                    resolution = 720 if 720 in resolutions else max(resolutions)
                    page.locator("#resolution").select_option(str(resolution))
                    page.evaluate("document.body.style.zoom = '0.8'; window.scrollTo(0, 250)")
                    frame()
                    page.screenshot(path=str(DOCS / "preview-light.png"))
                    page.evaluate("document.body.style.zoom = ''; window.scrollTo(0, 0)")

                    page.set_viewport_size({"width": 1440, "height": 1100})
                    page.locator("#settingsOpen").click()
                    page.locator("#settingsDialog[open]").wait_for()
                    page.locator("#downloadDir").fill("~/Downloads/MediaDock")
                    page.screenshot(path=str(DOCS / "settings.png"))
                    page.locator("#settingsClose").click()
                    page.set_viewport_size({"width": 1440, "height": 900})
                    page.locator("#ytdlpStatus").click()
                    page.locator("#dependencyDialog[open]").wait_for()
                    page.screenshot(path=str(DOCS / "dependencies.png"))
                    page.locator("#depClose").click()

                    frame()
                    page.locator("#addButton").click()
                    page.locator("#jobs .job").first.wait_for(timeout=15000)
                    for _ in range(24):
                        frame()
                        if page.locator("#jobs .job.downloading").count() and _ >= 8:
                            break
                        page.wait_for_timeout(250)
                    for _ in range(24):
                        frame()
                        page.wait_for_timeout(250)
                    if page.locator("#jobs .job:not(.done):not(.error):not(.cancelled) .job-actions .cancel").count():
                        page.locator("#jobs .job:not(.done):not(.error):not(.cancelled) .job-actions .cancel").first.click()
                    gif_from_frames(frames, DOCS / "demo.gif")
                    context.close()
                    browser.close()
            finally:
                server.terminate()
                try:
                    server.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    server.kill()
                    server.wait()
    for name in ("preview-dark.png", "preview-light.png", "settings.png", "dependencies.png", "demo.gif"):
        path = DOCS / name
        print(f"{path.relative_to(ROOT)}: {path.stat().st_size / 1024:.0f} KiB")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default=DEFAULT_URL, help="Public test video URL")
    arguments = parser.parse_args()
    capture(arguments.url)
