import shutil
import subprocess
import tempfile
import unittest
import json
from pathlib import Path
from unittest.mock import patch

from core import downloader


class AudioMergeTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "ffmpeg and ffprobe required")
    def test_finished_mp4_has_decodable_non_silent_audio(self):
        real_popen = subprocess.Popen
        ffmpeg = shutil.which("ffmpeg")
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder) / ".work"
            work.mkdir()
            source = work / "sample.mp4"
            generated = subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-f", "lavfi",
                                        "-i", "color=c=blue:s=160x90:r=10:d=1", "-f", "lavfi",
                                        "-i", "sine=frequency=440:duration=1", "-c:v", "mpeg4",
                                        "-c:a", "aac", "-shortest", str(source)], capture_output=True)
            self.assertEqual(generated.returncode, 0, generated.stderr.decode(errors="replace"))

            class FakeYtDlp:
                stdout = iter([f"FILE:{source}\n"])
                def wait(self): return 0
                def poll(self): return 0

            def start(args, **kwargs):
                return FakeYtDlp() if args[0] == "/fake/yt-dlp" else real_popen(args, **kwargs)

            with patch.object(downloader, "executable", side_effect=lambda name: "/fake/yt-dlp" if name == "yt-dlp" else ffmpeg), \
                 patch.object(downloader.subprocess, "Popen", side_effect=start):
                files = downloader.download("https://example.com/video", "video_audio", 720,
                                            config={"download_dir": folder, "speed_limit_mbps": 0, "cookies_file": ""})
            self.assertEqual(len(files), 1)
            self.assertTrue(Path(files[0]).is_file())
            self.assertFalse(work.exists())
            streams = downloader._streams(files[0])
            self.assertEqual(streams, {"video", "audio"})
            volume = subprocess.run([ffmpeg, "-i", files[0], "-map", "0:a:0", "-af", "volumedetect",
                                     "-f", "null", "-"], capture_output=True, text=True)
            self.assertEqual(volume.returncode, 0, volume.stderr[-500:])
            import re
            match = re.search(r"mean_volume:\s*(-?\d+(?:\.\d+)?) dB", volume.stderr)
            self.assertIsNotNone(match, volume.stderr[-500:])
            self.assertGreater(float(match.group(1)), -40)

    @unittest.skipUnless(shutil.which("yt-dlp") and shutil.which("ffmpeg") and shutil.which("ffprobe"), "yt-dlp and ffmpeg required")
    def test_real_ytdlp_merges_separate_video_and_audio_streams(self):
        ffmpeg = shutil.which("ffmpeg")
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            combined, video, audio = (root / name for name in ("combined.mp4", "video.mp4", "audio.m4a"))
            commands = [
                [ffmpeg, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=blue:s=160x90:r=10:d=1",
                 "-f", "lavfi", "-i", "sine=frequency=440:duration=1", "-c:v", "mpeg4", "-c:a", "aac", "-shortest", str(combined)],
                [ffmpeg, "-y", "-loglevel", "error", "-i", str(combined), "-an", "-c:v", "copy", str(video)],
                [ffmpeg, "-y", "-loglevel", "error", "-i", str(combined), "-vn", "-c:a", "copy", str(audio)],
            ]
            for command in commands:
                result = subprocess.run(command, capture_output=True)
                self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace")[-500:])
            info = {"id": "fixture", "title": "Fixture", "extractor": "generic", "extractor_key": "Generic",
                    "webpage_url": "https://example.com/fixture", "formats": [
                        {"format_id": "v", "url": video.as_uri(), "ext": "mp4", "vcodec": "mp4v", "acodec": "none", "height": 90},
                        {"format_id": "a", "url": audio.as_uri(), "ext": "m4a", "vcodec": "none", "acodec": "mp4a.40.2"},
                    ]}
            info_file = root / "fixture.info.json"
            info_file.write_text(json.dumps(info))
            output = root / "output"
            selector = "bv[height=90][ext=mp4]+ba[ext=m4a]/bv[height=90]+ba/b[height=90]"
            result = subprocess.run([shutil.which("yt-dlp"), "--enable-file-urls", "--load-info-json", str(info_file),
                                     "-f", selector, "--merge-output-format", "mp4", "-P", f"home:{output}",
                                     "-P", f"temp:{output / '.work'}", "--print", "after_move:FILE:%(filepath)s"],
                                    capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr[-700:])
            paths = [line[5:] for line in result.stdout.splitlines() if line.startswith("FILE:")]
            self.assertEqual(len(paths), 1)
            self.assertEqual(downloader._streams(paths[0]), {"video", "audio"})
            volume = subprocess.run([ffmpeg, "-i", paths[0], "-map", "0:a:0", "-af", "volumedetect",
                                     "-f", "null", "-"], capture_output=True, text=True)
            self.assertEqual(volume.returncode, 0, volume.stderr[-500:])
            import re
            match = re.search(r"mean_volume:\s*(-?\d+(?:\.\d+)?) dB", volume.stderr)
            self.assertIsNotNone(match, volume.stderr[-500:])
            self.assertGreater(float(match.group(1)), -40)


if __name__ == "__main__":
    unittest.main()
