import json
import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CATALOG_DIR = ROOT / "src/i18n"


class TranslationCatalogTests(unittest.TestCase):
    def test_english_and_indonesian_catalogs_cover_the_same_keys(self):
        english = json.loads((CATALOG_DIR / "en.json").read_text(encoding="utf-8"))
        indonesian = json.loads((CATALOG_DIR / "id.json").read_text(encoding="utf-8"))
        self.assertEqual(set(english), set(indonesian))
        self.assertTrue(all(isinstance(value, str) for value in english.values()))
        self.assertTrue(all(isinstance(value, str) for value in indonesian.values()))

    def test_qml_translation_keys_exist_in_both_catalogs(self):
        catalogs = {
            language: json.loads((CATALOG_DIR / f"{language}.json").read_text(encoding="utf-8"))
            for language in ("en", "id")
        }
        sources = "\n".join(
            path.read_text(encoding="utf-8")
            for path in (ROOT / "src").rglob("*.qml")
        )
        keys = set(re.findall(r'(?:\.t|translated)\("([^"]+)"', sources))
        self.assertTrue(keys, "expected to find literal translation keys")
        for language, catalog in catalogs.items():
            with self.subTest(language=language):
                self.assertEqual(keys - set(catalog), set())


if __name__ == "__main__":
    unittest.main()
