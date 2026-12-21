import unittest
from unittest.mock import patch

from core import downloader


class PlaylistTests(unittest.TestCase):
    def test_youtube_mix_probes_playlist_url_when_watch_url_resolves_as_one_video(self):
        url = "https://www.youtube.com/watch?v=crqsrHuEAoo&list=RDMMcrqsrHuEAoo&start_radio=1"
        single = {"title": "Current", "formats": [{"format_id": "136", "height": 720,
                                                      "vcodec": "avc1", "acodec": "none"}]}
        mix = {"title": "Mix", "entries": [{"id": "crqsrHuEAoo", "title": "Current", "ie_key": "Youtube"},
                                           {"id": "next-video", "title": "Next", "ie_key": "Youtube"}]}
        with patch.object(downloader, "_extract_json", side_effect=[single, mix, single]) as extract:
            media = downloader.inspect_link(url)
        self.assertEqual(media["playlist"]["count"], 2)
        self.assertEqual(media["playlist"]["current"]["id"], "crqsrHuEAoo")
        self.assertEqual(extract.call_args_list[1].args[0],
                         "https://www.youtube.com/playlist?list=RDMMcrqsrHuEAoo")

    def test_youtube_mix_still_offers_current_video_when_entries_are_unavailable(self):
        url = "https://www.youtube.com/watch?v=crqsrHuEAoo&list=RDMMcrqsrHuEAoo&start_radio=1"
        single = {"title": "Current", "formats": [{"format_id": "136", "height": 720,
                                                      "vcodec": "avc1", "acodec": "none"}]}
        with patch.object(downloader, "_extract_json", side_effect=[single, RuntimeError("Mix unavailable")]):
            media = downloader.inspect_link(url)
        self.assertEqual(media["playlist"]["count"], 0)
        self.assertEqual(media["playlist"]["items"], [])
        self.assertEqual(media["playlist"]["current"]["url"],
                         "https://www.youtube.com/watch?v=crqsrHuEAoo")
        self.assertIn("YouTube", media["playlist"]["error"])

    def test_youtube_mix_recovers_when_watch_playlist_extraction_fails(self):
        url = "https://www.youtube.com/watch?v=crqsrHuEAoo&list=RDMMcrqsrHuEAoo&start_radio=1"
        single = {"title": "Current", "formats": [{"format_id": "136", "height": 720,
                                                      "vcodec": "avc1", "acodec": "none"}]}
        mix = {"title": "Mix", "entries": [{"id": "crqsrHuEAoo", "title": "Current", "ie_key": "Youtube"}]}
        with patch.object(downloader, "_extract_json", side_effect=[RuntimeError("API error"), mix, single]):
            media = downloader.inspect_link(url)
        self.assertEqual(media["playlist"]["count"], 1)
        self.assertEqual(media["resolutions"], [720])

    def test_watch_url_is_detected_as_playlist_but_current_video_is_separate(self):
        url = "https://www.youtube.com/watch?v=B&list=PL123&index=2"
        playlist = {"_type": "playlist", "title": "My playlist", "entries": [
            {"id": "A", "title": "First", "ie_key": "Youtube"},
            {"id": "B", "title": "Second", "ie_key": "Youtube"},
            {"id": "C", "title": "Third", "ie_key": "Youtube"},
        ]}
        video = {"title": "Second", "formats": [
            {"format_id": "137", "height": 1080, "vcodec": "avc1", "acodec": "none"},
            {"format_id": "136", "height": 720, "vcodec": "avc1", "acodec": "none"},
        ]}
        with patch.object(downloader, "_extract_json", side_effect=[playlist, video]):
            media = downloader.inspect_link(url)
        self.assertEqual(media["resolutions"], [1080, 720])
        self.assertEqual(media["playlist"]["count"], 3)
        self.assertEqual(media["playlist"]["current"]["url"], "https://www.youtube.com/watch?v=B")
        self.assertEqual([item["title"] for item in media["playlist"]["items"]], ["First", "Second", "Third"])
        self.assertEqual(media["playlist"]["items"][0]["thumbnail"], "https://i.ytimg.com/vi/A/hqdefault.jpg")

    def test_each_selected_playlist_video_becomes_a_job(self):
        import app
        self.assertEqual(app.health()["api_version"], 6)
        media = {"title": "Second", "url": "https://www.youtube.com/watch?v=B", "resolutions": [1080, 720],
                 "playlist": {"title": "My playlist", "current": {"url": "https://www.youtube.com/watch?v=B", "title": "Second", "index": 2, "playlist_item_index": None},
                              "items": [{"url": f"https://www.youtube.com/watch?v={letter}", "title": title, "index": index, "playlist_item_index": None}
                                        for index, (letter, title) in enumerate([("A", "First"), ("B", "Second"), ("C", "Third")], 1)]}}
        request = app.QueueRequest(urls=["https://www.youtube.com/watch?v=B&list=PL123"], mode="video_audio",
                                   resolution=720, playlist_mode="first", first_count=2)
        with patch.object(app, "inspect_cached", return_value=media), patch.object(app, "build_command"), \
             patch.object(app.queue, "submit_items", side_effect=lambda items: items):
            jobs = app.add_jobs(request)
        self.assertEqual(len(jobs), 2)
        self.assertEqual([job["title"] for job in jobs], ["First", "Second"])
        self.assertTrue(all(job["resolution_is_cap"] for job in jobs))
        self.assertNotEqual(jobs[0]["url"], jobs[1]["url"])

        request.playlist_mode = "current"
        with patch.object(app, "inspect_cached", return_value=media), patch.object(app, "build_command"), \
             patch.object(app.queue, "submit_items", side_effect=lambda items: items):
            current_jobs = app.add_jobs(request)
        self.assertEqual(len(current_jobs), 1)
        self.assertEqual(current_jobs[0]["url"], "https://www.youtube.com/watch?v=B")
        self.assertFalse(current_jobs[0]["resolution_is_cap"])

        request.playlist_mode = "all"
        with patch.object(app, "inspect_cached", return_value=media), patch.object(app, "build_command"), \
             patch.object(app.queue, "submit_items", side_effect=lambda items: items):
            all_jobs = app.add_jobs(request)
        self.assertEqual(len(all_jobs), 3)


if __name__ == "__main__":
    unittest.main()
