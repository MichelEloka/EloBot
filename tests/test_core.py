"""Réglages, discussions, outils et programmes : ce qui est écrit sur le disque se relit tel quel, et rien d'autre n'est arrêté."""
import subprocess
import sys
import unittest
from unittest import mock

import psutil

from tests import HOME
from elobot import checks, core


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
        self.assertEqual(core.short_title("nemochonk-gsq-rco-iq2_xxs@strata"), "Mistral 5 Nano (Strata)")

    def test_engine_is_found(self):
        self.assertTrue((core.engine_root() / "setup.py").is_file())

    def test_card(self):
        """La carte qui a le plus de mémoire ; une phrase d'erreur de nvidia-smi veut dire « aucune »."""
        small, big = "0, GTX 1660, 610.7, 6144, 0, 40, [N/A], [N/A], 7.5, Enabled", "1, RTX 4070, 610.7, 12282, 500, 41, 200.00, 190.00, 8.9, Disabled"
        for text, expected in ((f"{small}\n{big}\n", (1, "RTX 4070", 12282.0, 190.0, 8.9, False)), ("No devices were found\n", None), ("", None)):
            with mock.patch.object(checks.subprocess, "run", return_value=mock.Mock(stdout=text)):
                g = checks.gpu()
            self.assertEqual(g and tuple(g[k] for k in ("index", "name", "total", "limit", "cap", "screen")), expected)

    def test_heaviest_programs(self):
        self.assertRegex(checks.heaviest(2), r"^\S.* \d+,\d Go, \S.* \d+,\d Go$")

    def test_stopping_the_server_spares_the_installation(self):
        """Une installation lancée depuis la page est une fille du serveur : l'arrêter ne doit pas l'emporter."""
        wait = "import time; time.sleep(60)"
        code = f"import subprocess, sys; print(*(subprocess.Popen([sys.executable, '-c', '{wait}'], stdout=subprocess.DEVNULL).pid for _ in 'ab'), flush=True); {wait}"
        server = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, text=True)
        engine, job = (psutil.Process(int(pid)) for pid in server.stdout.readline().split())
        try:
            core.write_json(core.DATA / "install.json", {"state": "running", "pid": job.pid, "created": job.create_time()})
            core.write_json(core.DATA / "server.json", {"pid": server.pid, "created": psutil.Process(server.pid).create_time()})
            with mock.patch.object(core, "call"), mock.patch.object(psutil, "wait_procs", lambda procs, timeout: ([], procs)):      # aucun ne s'arrête de lui-même
                core.stop_server(timeout=0.1)
            engine.wait(10)
            self.assertTrue(job.is_running())
        finally:
            (core.DATA / "install.json").unlink()
            for p in (engine, job, server):
                try:
                    p.kill()
                except psutil.Error:
                    pass
            server.communicate()

    def test_health_of_the_fake_server(self):
        self.assertEqual(core.health()["id"], "essai-35b-a3b-q3_k")


if __name__ == "__main__":
    unittest.main()
