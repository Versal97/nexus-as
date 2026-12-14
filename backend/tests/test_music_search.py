import unittest

from backend.app.music_search import parse_audd_result, _multipart


class MusicSearchTests(unittest.TestCase):
    def test_parse_song_match_and_links(self):
        data = parse_audd_result({
            "status": "success",
            "result": {
                "title": "Example Song",
                "artist": "Example Artist",
                "album": "Example Album",
                "release_date": "2024-01-01",
                "song_link": "https://audd.io/example",
                "spotify": {"external_urls": {"spotify": "https://open.spotify.com/track/example"}},
                "apple_music": {"url": "https://music.apple.com/example"},
            },
        })
        self.assertTrue(data["matched"])
        self.assertEqual(data["title"], "Example Song")
        self.assertEqual(data["artist"], "Example Artist")
        self.assertEqual(len(data["links"]), 3)

    def test_no_match_is_explicit(self):
        data = parse_audd_result({"status": "success", "result": None})
        self.assertFalse(data["matched"])
        self.assertIn("Совпадение не найдено", data["message"])

    def test_invalid_provider_payload_rejected(self):
        with self.assertRaises(ValueError):
            parse_audd_result({"status": "error"})

    def test_multipart_contains_audio_and_credentials(self):
        body = _multipart("test-boundary", "clip.m4a", "audio/mp4", b"audio-bytes", "server-secret")
        self.assertIn(b"api_token", body)
        self.assertIn(b"server-secret", body)
        self.assertIn(b"audio-bytes", body)
        self.assertIn(b"clip.m4a", body)


if __name__ == "__main__":
    unittest.main()
