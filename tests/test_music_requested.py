import unittest

from anonchat.music_requested import requested_tracks, requested_keys, is_requested, original_tracks, track_key


class RequestedTracksTest(unittest.TestCase):
    def test_list_size(self):
        self.assertEqual(len(original_tracks()), 1303)
        tracks = requested_tracks()
        self.assertGreater(len(tracks), 1303)
        self.assertEqual(len({track_key(t) for t in tracks}), len(tracks))

    def test_match(self):
        keys = requested_keys()
        self.assertTrue(is_requested({"artist": "MACAN", "title": "ASPHALT 8"}, keys))
        self.assertFalse(is_requested({"artist": "MACAN", "title": "Unrelated track"}, keys))


if __name__ == "__main__":
    unittest.main()
