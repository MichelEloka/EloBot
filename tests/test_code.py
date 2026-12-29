"""EloBot Code en vrai, avec un faux modèle : il le trouve seul, se sert de ses outils et parle français."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

import tests
from elobot import core, harness

EXE = harness._find_elobot()


@unittest.skipUnless(EXE, "EloBot Code n'est pas installé : elobot code install")
class Code(unittest.TestCase):
    def run_code(self, *args, cwd=None):
        env = {k: v for k, v in os.environ.items() if not k.startswith("OPENCODE")}
        env.update(harness._elobot(harness.Target(core.base_url(), tests.MODEL["model"], 65536), EXE)[1])
        r = subprocess.run([EXE, *args], capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, timeout=120, cwd=cwd, env=env)
        return r.returncode, r.stdout + r.stderr

    def test_speaks_french(self):
        code, out = self.run_code("mcp", "--help")
        self.assertEqual(code, 0, out)
        self.assertIn("Ajouter un serveur MCP", out)

    def test_writes_a_file(self):
        tests.asked.clear()
        tests.turns[:] = [{"tool": "write", "input": {"path": "salut.txt", "content": "bonjour"}}, {"content": "C'est fait."}]
        with tempfile.TemporaryDirectory(prefix="projet ", ignore_cleanup_errors=True) as folder:
            code, out = self.run_code("--standalone", "run", "Écris salut.txt", cwd=folder)
            self.assertTrue(tests.asked, out)
            tools = [t["function"]["name"] for t in next(a for a in tests.asked if a.get("tools"))["tools"]]
            self.assertIn("write", tools)
            self.assertEqual(code, 0, out)
            self.assertIn("C'est fait.", out)
            self.assertEqual((Path(folder) / "salut.txt").read_text(encoding="utf-8"), "bonjour", tools)
            self.assertEqual(tests.asked[0]["model"], tests.MODEL["model"])


if __name__ == "__main__":
    unittest.main()
