import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from core import downloader
from core.queue import DownloadQueue


class CoreTests(unittest.TestCase):
    def test_urls_and_format_commands(self):
        self.assertTrue(downloader.validate_url("https://www.tiktok.com/@user/video/123"))
        self.assertTrue(downloader.validate_url("https://www.youtube.com/watch?v=abc"))
        self.assertFalse(downloader.validate_url("file:///etc/passwd"))
        self.assertFalse(downloader.validate_url("http://user:password@example.com"))
        with tempfile.TemporaryDirectory() as folder, patch.object(downloader, "executable", return_value="/fake/tool"):
            config = {"download_dir": folder, "speed_limit_mbps": 2, "cookies_file": ""}
            video = downloader.build_command("https://example.com/watch", "video_audio", 1080, config=config)
            self.assertIn("bv[height=1080][ext=mp4]+ba[ext=m4a]/bv[height=1080]+ba/b[height=1080]", video)
            self.assertIn("--no-playlist", video)
            self.assertIn("--continue", video)
            self.assertIn("--part", video)
            self.assertIn("--fragment-retries", video)
            self.assertIn("1", video[video.index("--playlist-items") + 1:video.index("--playlist-items") + 2])
            self.assertIn("2M", video)
            silent = downloader.build_command("https://example.com/watch", "video_only", "best", config=config)
            self.assertIn("bv/b", silent)
            self.assertNotIn("--extract-audio", silent)
            audio = downloader.build_command("https://example.com/watch", "audio_only", audio_format="opus", config=config)
            self.assertIn("--add-metadata", audio)
            self.assertIn("--embed-thumbnail", audio)
            self.assertIn("opus", audio)
            self.assertIn("--extract-audio", audio)
            playlist_item = downloader.build_command("https://example.com/playlist", "video_audio", 720,
                                                      config=config, playlist_item_index=2, resolution_is_cap=True)
            self.assertIn("--yes-playlist", playlist_item)
            self.assertIn("2", playlist_item[playlist_item.index("--playlist-items") + 1:playlist_item.index("--playlist-items") + 2])
            self.assertIn("bv[height<=720]", playlist_item[playlist_item.index("-f") + 1])

    def test_download_reports_progress_and_file(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(downloader, "executable", return_value="/fake/tool"):
            result = Path(folder) / ".work" / "result.mp3"
            result.parent.mkdir()
            result.write_bytes(b"test")
            class FakeProcess:
                stdout = iter(["[download]  42.5% of 10.0MiB at 1.0MiB/s ETA 00:06\n", f"FILE:{result}\n"])
                def wait(self): return 0
                def poll(self): return 0
            updates = []
            with patch.object(downloader.subprocess, "Popen", return_value=FakeProcess()), patch.object(downloader, "_streams", return_value={"audio"}):
                files = downloader.download("https://example.com/watch", "audio_only", config={"download_dir": folder, "speed_limit_mbps": 0, "cookies_file": ""}, on_progress=updates.append)
            self.assertEqual(files, [str(Path(folder) / "result.mp3")])
            self.assertEqual(updates[0]["percent"], 42.5)
            self.assertEqual(updates[0]["speed"], "1.0MiB/s")

    def test_inspect_metadata_and_resolutions(self):
        payload = '{"title":"Example","duration":62,"thumbnail":"https://example.com/thumb.jpg","formats":[{"format_id":"a","height":720,"vcodec":"avc1","acodec":"none"},{"format_id":"b","height":1080,"vcodec":"avc1","acodec":"none"}]}'
        with patch.object(downloader, "executable", return_value="/fake/tool"), patch.object(downloader.subprocess, "run", return_value=SimpleNamespace(returncode=0, stdout=payload)):
            media = downloader.inspect_media("https://example.com/video")
        self.assertEqual(media["title"], "Example")
        self.assertEqual(media["resolutions"], [1080, 720])
        self.assertEqual(len(media["formats"]), 2)

    def test_node_runtime_is_enabled_when_available(self):
        with patch.object(downloader, "executable", return_value="/fake/tool"), \
             patch.object(downloader.shutil, "which", side_effect=lambda name: "/usr/bin/node" if name == "node" else None):
            args = downloader._base_args({"cookies_file": ""})
        self.assertIn("--js-runtimes", args)
        self.assertEqual(args[args.index("--js-runtimes") + 1], "node")

    def test_cookie_modes_use_cache_or_browser_live(self):
        with patch.object(downloader, "executable", return_value="/fake/tool"):
            cache = downloader._base_args({"cookies_mode": "browser_cache", "cookies_file": "/tmp/cookies.txt"})
            live = downloader._base_args({"cookies_mode": "browser_live", "cookies_browser": "firefox",
                                          "cookies_profile": "/tmp/profile", "cookies_file": "/tmp/cookies.txt"})
        self.assertEqual(cache[cache.index("--cookies") + 1], "/tmp/cookies.txt")
        self.assertNotIn("--cookies-from-browser", cache)
        self.assertIn("firefox:/tmp/profile", live)
        self.assertNotIn("--cookies", live)

    def test_youtube_403_retries_with_another_stream(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(downloader, "executable", return_value="/fake/tool"), \
             patch.object(downloader, "_streams", return_value={"audio"}):
            calls = []
            def fetch(command, *_args):
                calls.append(command)
                work = Path(folder) / ".work"
                if len(calls) == 1:
                    (work / "partial.part").write_bytes(b"partial")
                    raise RuntimeError("HTTP Error 403: Forbidden")
                self.assertFalse((work / "partial.part").exists())
                file = work / "audio.mp3"
                file.write_bytes(b"audio")
                return [str(file)]
            with patch.object(downloader, "_fetch_with_ytdlp", side_effect=fetch):
                files = downloader.download("https://www.youtube.com/watch?v=abc", "audio_only",
                                            config={"download_dir": folder, "speed_limit_mbps": 0, "cookies_file": ""})
            self.assertEqual(len(calls), 2)
            self.assertEqual(calls[1][calls[1].index("-f") + 1], "ba[ext=webm]/bestaudio/best")
            self.assertEqual(files, [str(Path(folder) / "audio.mp3")])

    def test_queue_respects_parallel_limit_and_cancellation(self):
        release = threading.Event()
        started = threading.Event()
        guard = threading.Lock()
        current = 0
        peak = 0
        def fake_download(**kwargs):
            nonlocal current, peak
            with guard:
                current += 1
                peak = max(peak, current)
                if current == 3:
                    started.set()
            release.wait(3)
            with guard:
                current -= 1
            return ["/tmp/fake.mp4"]
        with tempfile.TemporaryDirectory() as folder, patch("core.queue.load_config", return_value={"download_dir": folder, "concurrent_downloads": 3}), patch("core.queue.download", side_effect=fake_download):
            queue = DownloadQueue(state_file=Path(folder) / "jobs.json")
            jobs = queue.submit([f"https://example.com/{index}" for index in range(4)])
            try:
                self.assertTrue(started.wait(3))
                self.assertEqual(peak, 3)
                self.assertEqual(queue.public(jobs[3]["id"])["status"], "queued")
                queue.cancel(jobs[3]["id"])
                self.assertEqual(queue.public(jobs[3]["id"])["status"], "cancelled")
            finally:
                release.set()
            deadline = time.monotonic() + 3
            while queue.active and time.monotonic() < deadline:
                time.sleep(0.01)
            self.assertEqual(queue.active, 0)

    def test_cancelling_one_playlist_item_keeps_completed_sibling(self):
        second_started = threading.Event()
        def fake_download(**kwargs):
            folder = Path(kwargs["output_dir"])
            folder.mkdir(parents=True, exist_ok=True)
            if kwargs["url"].endswith("/one"):
                file = folder / "one.mp4"
                file.write_bytes(b"complete")
                return [str(file)]
            (folder / "partial.part").write_bytes(b"partial")
            second_started.set()
            while not kwargs["cancel_event"].wait(0.01):
                pass
            raise InterruptedError("cancelled")
        with tempfile.TemporaryDirectory() as folder, patch("core.queue.load_config", return_value={"download_dir": folder, "concurrent_downloads": 2}), \
             patch("core.queue.download", side_effect=fake_download):
            queue = DownloadQueue(state_file=Path(folder) / "jobs.json")
            jobs = queue.submit(["https://example.com/one", "https://example.com/two"])
            self.assertTrue(second_started.wait(3))
            deadline = time.monotonic() + 3
            while queue.public(jobs[0]["id"])["status"] != "done" and time.monotonic() < deadline:
                time.sleep(0.01)
            self.assertEqual(queue.public(jobs[0]["id"])["status"], "done")
            queue.cancel(jobs[1]["id"])
            while queue.active and time.monotonic() < deadline:
                time.sleep(0.01)
            self.assertEqual(queue.public(jobs[1]["id"])["status"], "cancelled")
            self.assertTrue((Path(folder) / jobs[0]["id"] / "one.mp4").is_file())
            self.assertFalse((Path(folder) / jobs[1]["id"]).exists())


if __name__ == "__main__":
    unittest.main()
