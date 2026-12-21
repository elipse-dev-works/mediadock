import tempfile
import unittest
import shutil
import subprocess
import base64
from pathlib import Path
from unittest.mock import patch

from mutagen.id3 import APIC, ID3, TIT2, TPE1
from mutagen.mp4 import MP4, MP4Cover
from mutagen.oggopus import OggOpus
from mutagen.flac import Picture

from core.media_library import audio_metadata, embedded_cover
from core.queue import DownloadQueue


class LibraryTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg required")
    def test_reads_saved_audio_tags_and_embedded_cover(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "song.mp3"
            subprocess.run([shutil.which("ffmpeg"), "-y", "-loglevel", "error", "-f", "lavfi",
                            "-i", "sine=frequency=440:duration=1", str(path)], check=True)
            cover = b"\xff\xd8\xff\xe0test-image"
            tags = ID3(path)
            tags.add(TIT2(encoding=3, text="Sample song"))
            tags.add(TPE1(encoding=3, text="Sample artist"))
            tags.add(APIC(encoding=3, mime="image/jpeg", type=3, desc="Cover", data=cover))
            tags.save(path)
            metadata = audio_metadata(path)
            self.assertEqual(metadata["title"], "Sample song")
            self.assertEqual(metadata["artist"], "Sample artist")
            self.assertTrue(metadata["has_cover"])
            self.assertEqual(embedded_cover(path), (cover, "image/jpeg"))

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg required")
    def test_reads_m4a_and_opus_cover_art(self):
        with tempfile.TemporaryDirectory() as root:
            cover = b"\xff\xd8\xff\xe0test-image"
            for suffix, codec in (("m4a", "aac"), ("opus", "libopus")):
                with self.subTest(suffix=suffix):
                    path = Path(root) / f"song.{suffix}"
                    subprocess.run([shutil.which("ffmpeg"), "-y", "-loglevel", "error", "-f", "lavfi",
                                    "-i", "sine=frequency=440:duration=1", "-c:a", codec, str(path)], check=True)
                    if suffix == "m4a":
                        tags = MP4(path)
                        tags["\xa9nam"] = ["Sample song"]
                        tags["\xa9ART"] = ["Sample artist"]
                        tags["covr"] = [MP4Cover(cover, imageformat=MP4Cover.FORMAT_JPEG)]
                    else:
                        tags = OggOpus(path)
                        tags["title"] = ["Sample song"]
                        tags["artist"] = ["Sample artist"]
                        picture = Picture()
                        picture.mime = "image/jpeg"
                        picture.data = cover
                        tags["metadata_block_picture"] = [base64.b64encode(picture.write()).decode("ascii")]
                    tags.save()
                    self.assertEqual(audio_metadata(path)["title"], "Sample song")
                    self.assertEqual(audio_metadata(path)["artist"], "Sample artist")
                    self.assertEqual(embedded_cover(path), (cover, "image/jpeg"))

    def test_storage_and_deletion_keep_history_and_partial_jobs(self):
        with tempfile.TemporaryDirectory() as root, patch("core.queue.load_config", return_value={"download_dir": root, "concurrent_downloads": 0}):
            queue = DownloadQueue(state_file=Path(root) / "jobs.json")
            finished_id = queue.submit(["https://example.com/finished"])[0]["id"]
            partial_id = queue.submit(["https://example.com/partial"])[0]["id"]
            finished_dir = Path(root) / finished_id
            partial_dir = Path(root) / partial_id / ".work"
            finished_dir.mkdir()
            partial_dir.mkdir(parents=True)
            finished = finished_dir / "video.mp4"
            finished.write_bytes(b"video data")
            (partial_dir / "video.part").write_bytes(b"partial")
            with queue.lock:
                queue.jobs[finished_id].update(status="done", files=[str(finished)])
            self.assertEqual(queue.storage()["bytes"], 10)
            self.assertEqual(queue.clear_finished()["deleted"], 1)
            self.assertFalse(finished.exists())
            self.assertTrue((partial_dir / "video.part").exists())
            self.assertEqual(queue.public(finished_id)["files"], [])
            self.assertIsNotNone(queue.public(finished_id)["deleted_at"])
            self.assertEqual(queue.storage()["bytes"], 0)
            queue.shutdown()

    def test_deletion_rejects_file_outside_job_folder(self):
        with tempfile.TemporaryDirectory() as root, patch("core.queue.load_config", return_value={"download_dir": root, "concurrent_downloads": 0}):
            queue = DownloadQueue(state_file=Path(root) / "jobs.json")
            job_id = queue.submit(["https://example.com/file"])[0]["id"]
            outside = Path(root) / "other.mp4"
            outside.write_bytes(b"keep")
            with queue.lock:
                queue.jobs[job_id].update(status="done", files=[str(outside)])
            with self.assertRaises(ValueError):
                queue.delete_files(job_id)
            self.assertTrue(outside.exists())
            queue.shutdown()


if __name__ == "__main__":
    unittest.main()
