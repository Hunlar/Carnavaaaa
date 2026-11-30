import unittest

from app.i18n.translator import get_language_pack, normalize_language_code, tr


class TurkishLanguageTests(unittest.TestCase):
    def test_turkish_is_supported(self):
        self.assertEqual(normalize_language_code("tr-TR"), "tr")
        self.assertEqual(tr("tr", "main-ttl"), "👾 Ana menü")

    def test_missing_turkish_keys_fall_back_to_english(self):
        pack = get_language_pack("tr")
        self.assertEqual(pack["menu-profile"], "👤 Profil")
        self.assertIn("game-win", pack)


if __name__ == "__main__":
    unittest.main()
