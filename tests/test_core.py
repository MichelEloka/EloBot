"""Réglages, discussions et outils : ce qui est écrit sur le disque se relit tel quel."""
import unittest

from tests import HOME
from elobot import core


class Core(unittest.TestCase):
    def test_data_is_temporary(self):
        self.assertTrue(core.DATA.is_relative_to(HOME))

    def test_settings_round_trip(self):
        core.save_settings(system="Réponds en français, à l'aise.", temperature=0.4)
        self.assertEqual(core.settings()["system"], "Réponds en français, à l'aise.")
        self.assertEqual(core.settings()["temperature"], 0.4)
        self.assertEqual(core.settings()["port"], 8081)

    def test_network_access_always_has_a_key(self):
        opened = core.set_access(True)
        self.assertGreater(len(opened["key"]), 20)
        self.assertEqual(core.access_key(), opened["key"])
        self.assertEqual(core.set_access(False)["key"], "")
        self.assertEqual(core.access_key(), "")

    def test_tools(self):
        core.save_tool("mon outil", "https://exemple.fr/mcp")
        core.save_tool("local", 'node "C:/un dossier/outil.mjs"')
        self.assertEqual(core.tools()["mon-outil"], {"url": "https://exemple.fr/mcp"})
        self.assertEqual(core.tools()["local"]["args"], ["C:/un dossier/outil.mjs"])
        core.delete_tool("local")
        self.assertNotIn("local", core.tools())
        with self.assertRaises(core.EloError):
            core.save_tool("", "rien")

    def test_short_titles(self):
        self.assertEqual(core.short_title("qwen4-35b-a3b-gsq-rco-q3_k"), "Qwen4 35B")
        self.assertEqual(core.short_title("qwen4-35b-a3b@strata"), "Qwen4 35B (Strata)")

    def test_engine_is_found(self):
        self.assertTrue((core.engine_root() / "setup.py").is_file())

    def test_health_of_the_fake_server(self):
        self.assertEqual(core.health()["id"], "essai-35b-a3b-q3_k")


if __name__ == "__main__":
    unittest.main()
