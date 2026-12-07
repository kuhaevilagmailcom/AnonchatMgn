import unittest

from anonchat.music_game import matches, normalize, transliterate


class MusicAnswers(unittest.TestCase):
    def test_title_artist_alias(self):
        track = {"title": "Малиновая Лада", "artist": "GAYAZOV$ BROTHER$",
                 "aliases": ["гаязовы", "гаязов бразерс"]}
        for value in ("МАЛИНОВАЯ ЛАДА", "malinovaya lada", "малиновая лда",
                      "гаязовы", "Gayazov Brother", "гаязов бразерс"):
            self.assertTrue(matches(value, track), value)
        for value in ("лада", "привет", "", "брат", "a" * 201):
            self.assertFalse(matches(value, track), value)

    def test_normalization(self):
        self.assertEqual(normalize(" Ёлка!!! "), "елка")
        self.assertEqual(transliterate("моя песня"), "moya pesnya")


if __name__ == "__main__":
    unittest.main()
