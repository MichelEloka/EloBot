"""Les réglages écrits pour chaque harness : le bon serveur, le bon modèle, et rien hors de data/."""
import json
import unittest
from pathlib import Path
from unittest import mock

from tests import HOME, MODEL
from elobot import core, harness

try:
    import tomllib
except ImportError:                                   # Python 3.10
    tomllib = None

OTHER = {"id": "autre-24b-q4_k", "ok": True, "engine": "poly", "context": 32768, "images": False}


class Harness(unittest.TestCase):
    def setUp(self):
        patch = mock.patch.object(core, "installed", return_value=[OTHER])
        patch.start()
        self.addCleanup(patch.stop)
        self.target = harness.target()

    def test_target(self):
        self.assertEqual((self.target.model, self.target.context), (MODEL["model"], 65536))
        self.assertEqual([t.model for t in self.target.every()], [MODEL["model"], OTHER["id"]])

    def test_every_tool_gets_our_server_and_model(self):
        for app in harness.APPS:
            if not app["make"] or app["id"] in ("elobot", "cline"):      # le premier trouve seul ses modèles, le second les range lui-même
                continue
            with self.subTest(app["id"]):
                cmd, env = app["make"](self.target, app["id"])
                files = [p for p in (HOME / "data" / "harness").rglob("*") if p.is_file()]
                text = " ".join([*cmd, *env.values(), *(p.read_text(encoding="utf-8") for p in files)])
                self.assertIn(MODEL["model"], text)
                self.assertIn(core.base_url(), text)
                self.assertTrue(all(Path(p).is_relative_to(HOME) for p in files))

    def test_opencode_lists_every_model(self):
        cmd, env = harness._opencode(self.target, "opencode")
        config = json.loads(Path(env["OPENCODE_CONFIG"]).read_text(encoding="utf-8"))
        self.assertEqual(config["model"], f"elobot/{MODEL['model']}")
        self.assertEqual(set(config["providers"]["elobot"]["models"]), {MODEL["model"], OTHER["id"]})
        self.assertIn("--standalone", cmd)

    @unittest.skipIf(tomllib is None, "tomllib arrive avec Python 3.11")
    def test_codex_keeps_what_codex_wrote(self):
        _cmd, env = harness._codex(self.target, "codex")
        file = Path(env["CODEX_HOME"]) / "config.toml"
        file.write_text(file.read_text(encoding="utf-8") + '\n[projects."/mon/projet"]\ntrust_level = "trusted"\n', encoding="utf-8")
        harness._codex(self.target, "codex")
        config = tomllib.loads(file.read_text(encoding="utf-8"))
        self.assertEqual(config["projects"]["/mon/projet"]["trust_level"], "trusted")
        self.assertEqual(config["model"], MODEL["model"])

    def test_vscode_keeps_the_other_entries(self):
        file = HOME / "vscode" / "chatLanguageModels.json"
        file.parent.mkdir(exist_ok=True)
        file.write_text('[{"name": "Autre", "vendor": "ollama"}]', encoding="utf-8")
        harness.connect_vscode(file)
        self.assertEqual([r["name"] for r in json.loads(file.read_text(encoding="utf-8"))], ["Autre", "EloBot"])
        self.assertEqual(len(list(file.parent.glob("*.bak"))), 1)

    def test_unknown_harness(self):
        with self.assertRaises(core.EloError):
            harness.find("nimporte")


if __name__ == "__main__":
    unittest.main()
