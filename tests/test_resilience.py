import json
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from core import browser_cookies, downloader
from core.queue import DownloadQueue


def wait_for(predicate, timeout=4):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.01)
    return False


class ResilienceTests(unittest.TestCase):
    def test_paused_partial_survives_restart_and_resumes(self):
        started = threading.Event()
        calls = []

        def fake_download(**kwargs):
            folder = Path(kwargs["output_dir"])
            work = folder / ".work"
            work.mkdir(parents=True, exist_ok=True)
            partial = work / "video.part"
            calls.append(partial.exists())
            if len(calls) == 1:
                partial.write_bytes(b"partial")
                started.set()
                kwargs["pause_event"].wait(3)
                raise downloader.PausedDownload("paused")
            self.assertEqual(partial.read_bytes(), b"partial")
            final = folder / "video.mp4"
            final.write_bytes(b"finished")
            return [str(final)]

        with tempfile.TemporaryDirectory() as folder, \
             patch("core.queue.load_config", return_value={"download_dir": folder, "concurrent_downloads": 1}), \
             patch("core.queue.download", side_effect=fake_download):
            state_file = Path(folder) / "jobs.json"
            first = DownloadQueue(state_file=state_file)
            job_id = first.submit(["https://example.com/video"])[0]["id"]
            self.assertTrue(started.wait(3))
            first.pause(job_id)
            self.assertTrue(wait_for(lambda: first.public(job_id)["status"] == "paused"))
            self.assertTrue((Path(folder) / job_id / ".work/video.part").is_file())
            self.assertEqual(json.loads(state_file.read_text())[0]["status"], "paused")
            restored = DownloadQueue(state_file=state_file)
            self.assertEqual(restored.public(job_id)["status"], "paused")
            restored.resume(job_id)
            self.assertTrue(wait_for(lambda: restored.public(job_id)["status"] == "done"))
            self.assertEqual(calls, [False, True])

    def test_transient_network_error_retries_same_job(self):
        calls = []

        def fake_download(**kwargs):
            calls.append(kwargs["output_dir"])
            if len(calls) == 1:
                raise RuntimeError("Connection timed out")
            path = Path(kwargs["output_dir"]) / "done.mp4"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"done")
            return [str(path)]

        with tempfile.TemporaryDirectory() as folder, \
             patch("core.queue.load_config", return_value={"download_dir": folder, "concurrent_downloads": 1}), \
             patch("core.queue.download", side_effect=fake_download):
            queue = DownloadQueue(state_file=Path(folder) / "jobs.json")
            job_id = queue.submit(["https://example.com/video"])[0]["id"]
            self.assertTrue(wait_for(lambda: queue.public(job_id)["status"] == "done", timeout=5))
            self.assertEqual(queue.public(job_id)["attempts"], 1)
            self.assertEqual(calls[0], calls[1])

    def test_browser_discovery_uses_newest_cookie_database(self):
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            chrome = home / ".config/google-chrome/Default/Network/Cookies"
            firefox = home / ".mozilla/firefox/profile.default/cookies.sqlite"
            chrome.parent.mkdir(parents=True)
            firefox.parent.mkdir(parents=True)
            chrome.write_bytes(b"chrome")
            firefox.write_bytes(b"firefox")
            chrome_wal = Path(str(chrome) + "-wal")
            chrome_wal.write_bytes(b"active")
            chrome.touch()
            firefox.touch()
            import os
            os.utime(chrome, (100, 100))
            os.utime(chrome_wal, (300, 300))
            os.utime(firefox, (200, 200))
            found = browser_cookies.discover_browsers(system="Linux", home=home)
            self.assertEqual([item["browser"] for item in found], ["chrome", "firefox"])
            self.assertEqual(found[0]["profile"], str(chrome.parent.parent))

    def test_browser_export_writes_cookie_cache_once(self):
        with tempfile.TemporaryDirectory() as folder:
            cache = Path(folder) / "data/cookies.txt"
            profile = str(Path(folder) / "profile")
            candidates = [{"browser": "chrome", "name": "Chrome", "profile": profile, "modified_at": 100}]

            class FakeYDL:
                def __init__(self, params):
                    self.params = params
                    self.cookiejar = [object()]

                def __enter__(self):
                    return self

                def __exit__(self, *_args):
                    Path(self.params["cookiefile"]).write_text("# Netscape HTTP Cookie File\n")

            with patch.object(browser_cookies, "COOKIE_CACHE", cache), \
                 patch.object(browser_cookies, "discover_browsers", return_value=candidates), \
                 patch("yt_dlp.YoutubeDL", FakeYDL), \
                 patch.object(browser_cookies, "save_config") as save:
                browser_cookies.export_browser_cookies("chrome", profile)
            self.assertTrue(cache.is_file())
            self.assertEqual(save.call_args.args[0]["cookies_mode"], "browser_cache")
            self.assertEqual(save.call_args.args[0]["cookies_file"], str(cache))

    def test_windows_locked_browser_gets_retry_instruction(self):
        with tempfile.TemporaryDirectory() as folder:
            profile = str(Path(folder) / "profile")
            candidates = [{"browser": "edge", "name": "Edge", "profile": profile, "modified_at": 100}]
            with patch.object(browser_cookies, "COOKIE_CACHE", Path(folder) / "data/cookies.txt"), \
                 patch.object(browser_cookies, "discover_browsers", return_value=candidates), \
                 patch.object(browser_cookies.platform, "system", return_value="Windows"), \
                 patch("yt_dlp.YoutubeDL", side_effect=PermissionError("database is locked")):
                with self.assertRaisesRegex(RuntimeError, "Закройте Edge"):
                    browser_cookies.export_browser_cookies("edge", profile)

    def test_cookie_cache_warning_after_48_hours(self):
        with patch.object(browser_cookies.time, "time", return_value=48 * 3600 + 1):
            status = browser_cookies.cookie_status({"cookies_mode": "browser_cache", "cookies_updated_at": 0.5})
        self.assertTrue(status["stale"])

    def test_browser_api_reports_windows_lock_as_retryable(self):
        import app
        from fastapi import HTTPException
        profile = "C:/Users/test/Profile"
        candidate = {"browser": "chrome", "name": "Chrome", "profile": profile, "modified_at": 100}
        with patch.object(app, "discover_browsers", return_value=[candidate]), \
             patch.object(app, "export_browser_cookies", side_effect=RuntimeError("Закройте браузер на пару секунд и нажмите «Повторить».")):
            with self.assertRaises(HTTPException) as caught:
                app.import_browser_cookies(app.BrowserCookieRequest(browser="chrome", profile=profile))
        self.assertEqual(caught.exception.status_code, 409)

    def test_windows_rejects_live_browser_mode(self):
        import app
        from fastapi import HTTPException
        profile = "C:/Users/test/Profile"
        candidate = {"browser": "chrome", "name": "Chrome", "profile": profile, "modified_at": 100}
        with patch.object(app, "discover_browsers", return_value=[candidate]), \
             patch.object(app.sys, "platform", "win32"):
            with self.assertRaises(HTTPException) as caught:
                app.import_browser_cookies(app.BrowserCookieRequest(browser="chrome", profile=profile, mode="browser_live"))
        self.assertEqual(caught.exception.status_code, 400)

    def test_authorization_error_during_inspection_marks_cached_session(self):
        import app
        with patch.object(app, "inspect_link", side_effect=RuntimeError("Sign in to confirm you're not a bot")), \
             patch.object(app, "cookie_status", return_value={"mode": "browser_cache"}), \
             patch.object(app, "save_config") as save:
            with self.assertRaises(RuntimeError):
                app.inspect_cached("https://example.com/auth-test")
        save.assert_called_once_with({"cookies_auth_warning": True})


if __name__ == "__main__":
    unittest.main()
