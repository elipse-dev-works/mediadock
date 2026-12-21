import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import app
from core import extension_cookies
from core.queue import DownloadQueue


URL = "https://www.youtube.com/watch?v=example"
COOKIE = {"name": "session", "value": "private-token", "domain": ".youtube.com", "path": "/"}
MEDIA = {"title": "Example", "url": URL, "thumbnail": "https://example.com/cover.jpg",
         "duration": 10, "resolutions": [1080, 720],
         "formats": [{"vcodec": "avc1", "acodec": "none"}, {"vcodec": "none", "acodec": "opus"}]}


class ExtensionTests(unittest.TestCase):
    def test_extension_cors_is_limited_to_extension_origins(self):
        middleware = next(entry for entry in app.app.user_middleware if entry.cls.__name__ == "CORSMiddleware")
        self.assertIn("chrome-extension", middleware.kwargs["allow_origin_regex"])
        self.assertIn("moz-extension", middleware.kwargs["allow_origin_regex"])
        self.assertNotIn("*", middleware.kwargs["allow_origins"] if "allow_origins" in middleware.kwargs else [])

    def test_cookie_file_is_private_and_rejects_other_domains(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(extension_cookies, "COOKIE_DIR", Path(folder)):
            path = extension_cookies.create_cookie_file(URL, [COOKIE])
            self.assertIn("private-token", path.read_text())
            if __import__("os").name != "nt":
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            with self.assertRaises(ValueError):
                extension_cookies.create_cookie_file(URL, [{**COOKIE, "domain": ".other.com"}])

    def test_info_with_cookies_uses_private_inspection_and_removes_file(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(extension_cookies, "COOKIE_DIR", Path(folder)), \
             patch.object(app, "inspect_cached") as cache, patch.object(app, "inspect_link", return_value=MEDIA) as inspect:
            result = app.extension_info(app.ExtensionInfoRequest(url=URL, cookies=[app.PageCookie(**COOKIE)]))
            self.assertEqual(result["resolutions"], [1080, 720])
            self.assertTrue(result["modes"]["video_audio"])
            cache.assert_not_called()
            self.assertEqual(inspect.call_args.kwargs["config"]["cookies_mode"], "manual")
            self.assertEqual(list(Path(folder).glob("session-*")), [])

    def test_download_queues_one_job_without_exposing_cookie_path(self):
        request = app.ExtensionDownloadRequest(url=URL, cookies=[app.PageCookie(**COOKIE)], mode="video_audio", resolution=720)
        with tempfile.TemporaryDirectory() as folder, patch.object(extension_cookies, "COOKIE_DIR", Path(folder)), \
             patch.object(app, "inspect_link", return_value=MEDIA), patch.object(app, "build_command"), \
             patch.object(app.queue, "submit_items", return_value=[{"id": "a" * 32, "title": "Example", "status": "queued", "percent": 0}]) as submit:
            result = app.extension_download(request)
            item = submit.call_args.args[0][0]
            self.assertEqual(item["resolution"], 720)
            self.assertEqual(item["extension_cookie_file"], str(next(Path(folder).glob("session-*"))))
            self.assertNotIn("private-token", str(result))
            self.assertNotIn("extension_cookie_file", str(result))

    def test_download_requires_inspected_resolution(self):
        with patch.object(app, "inspect_cached", return_value=MEDIA):
            with self.assertRaises(app.HTTPException):
                app.extension_download(app.ExtensionDownloadRequest(url=URL, resolution=4320))

    def test_queue_hides_cookies_and_removes_them_after_completion(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(extension_cookies, "COOKIE_DIR", Path(folder)), \
             patch.object(DownloadQueue, "_dispatch"):
            cookie_file = extension_cookies.create_cookie_file(URL, [COOKIE])
            queue = DownloadQueue(Path(folder) / "jobs.json")
            job = queue.submit_items([{"url": URL, "extension_cookie_file": str(cookie_file)}])[0]
            self.assertNotIn("extension_cookie_file", job)
            with patch("core.queue.download", return_value=[]), patch("core.queue.load_config", return_value={"download_dir": folder}):
                queue.active = 1
                queue._run(job["id"])
            self.assertEqual(queue.public(job["id"])["status"], "done")
            self.assertFalse(cookie_file.exists())


if __name__ == "__main__":
    unittest.main()
