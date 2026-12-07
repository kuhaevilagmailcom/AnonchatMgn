import unittest

from anonchat.music_requested import requested_tracks, requested_keys, is_requested


class RequestedTracksTest(unittest.TestCase):
    def test_list_size(self):
        self.assertEqual(len(requested_tracks()), 1303)
        self.assertEqual(len({(t["artist"], t["title"]) for t in requested_tracks()}), 1303)

    def test_match(self):
        keys = requested_keys()
        self.assertTrue(is_requested({"artist": "MACAN", "title": "ASPHALT 8"}, keys))
        self.assertFalse(is_requested({"artist": "MACAN", "title": "Unrelated track"}, keys))


if __name__ == "__main__":
    unittest.main()
