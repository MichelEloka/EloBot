"""Le catalogue lu dans les vraies tables de PolyStrata, sur ce système."""
import unittest

from elobot import catalog, core


class Catalog(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.families = {f["family"]: f for f in catalog.catalog(fresh=True)["families"]}

    def test_families(self):
        self.assertGreaterEqual(len(self.families), 14, list(self.families))
        for name in ("qwen4", "qwen36", "gemma4", "lfm25"):
            self.assertIn(name, self.families)
        self.assertIn("qwen4-gsq", self.families)
        for f in self.families.values():
            self.assertTrue(f["title"] and f["sizes"], f["family"])

    def test_linux_only_models_are_refused_elsewhere(self):
        alone = [f for f in self.families.values() if f["engine"] == "poly" and all(z["fit"] == "linux" for z in f["sizes"])]
        self.assertEqual(bool(alone), core.WIN)
        if alone:
            with self.assertRaises(core.EloError):
                catalog.start_install(alone[0]["family"], alone[0]["sizes"][0]["model"])

    def test_own_file_must_exist(self):
        with self.assertRaises(core.EloError):
            catalog.start_own("nulle/part.gguf")


if __name__ == "__main__":
    unittest.main()
