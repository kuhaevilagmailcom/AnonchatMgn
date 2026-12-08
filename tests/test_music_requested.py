import unittest
import json
import tempfile
from pathlib import Path
from unittest.mock import patch

from anonchat.music_requested import requested_tracks, requested_keys, is_requested, original_tracks, track_key


class RequestedTracksTest(unittest.TestCase):
    def test_list_size(self):
        self.assertEqual(len(original_tracks()), 1303)
        tracks = requested_tracks()
        self.assertGreater(len(tracks), 1303)
        self.assertEqual(len({track_key(t) for t in tracks}), len(tracks))

    def test_discovered_catalog_merges_existing_tags(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "discovered_tracks.json"
            path.write_text(json.dumps([
                {"artist": "MACAN", "title": "ASPHALT 8", "categories": ["live_chart"], "release_year": 2022},
                {"artist": "Test New Artist", "title": "Test New Track", "categories": ["live_chart"], "release_year": 2026},
            ]), encoding="utf-8")
            with patch("anonchat.music_requested.discovery_path", return_value=path):
                rows = {track_key(t): t for t in requested_tracks()}
                self.assertIn("live_chart", rows[("macan", "asphalt 8")]["categories"])
                self.assertEqual(rows[("test new artist", "test new track")]["release_year"], 2026)
                self.assertIn(("test new artist", "test new track"), requested_keys())

    def test_match(self):
        keys = requested_keys()
        self.assertTrue(is_requested({"artist": "MACAN", "title": "ASPHALT 8"}, keys))
        self.assertFalse(is_requested({"artist": "MACAN", "title": "Unrelated track"}, keys))


if __name__ == "__main__":
    unittest.main()
