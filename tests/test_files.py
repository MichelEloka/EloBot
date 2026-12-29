"""Les fichiers livrés : la page web, la traduction d'EloBot Code et les installeurs."""
import json
import re
import shutil
import subprocess
import sys
import unittest

from tests import APP
from elobot import __version__


class Files(unittest.TestCase):
    def test_page_files_exist(self):
        text = (APP / "web" / "index.html").read_text(encoding="utf-8")
        for name in re.findall(r'(?:src|href)="/?([\w./-]+\.(?:js|css|svg|ico|png|woff2))', text):
            name = name.removeprefix("elobot/")       # l'adresse que serve.py donne au dossier web/
            self.assertTrue((APP / "web" / name).is_file() or (APP / "web" / "img" / name).is_file(), name)

    def test_json(self):
        for f in [*(APP / "web").glob("*.json"), APP / "code" / "changes" / "elobot-theme.json"]:
            json.loads(f.read_text(encoding="utf-8"))

    @unittest.skipUnless(shutil.which("node"), "Node.js n'est pas là")
    def test_scripts_parse(self):
        for f in [*(APP / "web").glob("*.js"), *(APP / "code" / "changes").glob("*.mjs")]:
            r = subprocess.run(["node", "--check", str(f)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)

    def test_translation_keeps_the_variables(self):
        """Chaque ${…} d'une phrase traduite vient de la phrase d'origine : sinon le programme ne se compile pas, ou plante."""
        holes = lambda s: {re.sub(r'"[^"]*"', '""', h) for h in re.findall(r"\$\{([^{}]*)\}", s)}      # noqa: E731 - les mots entre guillemets se traduisent
        lines = [x for x in (APP / "code" / "changes" / "french.txt").read_text(encoding="utf-8").splitlines() if x and not x.startswith("#")]
        self.assertGreater(len(lines), 1000)
        for line in lines:
            english, arrow, french = line.partition(" => ")
            self.assertTrue(arrow and english and french, line)
            self.assertLessEqual(holes(french), holes(english), line)

    def test_both_installers_use_the_same_engine(self):
        tags = {re.search(r"TAG=(v[\w.-]+)", (APP / f).read_text(encoding="utf-8"))[1] for f in ("install.sh", "install.cmd")}
        self.assertEqual(len(tags), 1)

    def test_windows_scripts_are_plain_ascii(self):
        for f in ("install.cmd", "bin/elobot.cmd"):
            (APP / f).read_bytes().decode("ascii")

    def test_changelog_has_this_version(self):
        self.assertIn(f"## [{__version__}]", (APP / "CHANGELOG.md").read_text(encoding="utf-8"))

    def test_installer_help(self):
        r = subprocess.run([sys.executable, str(APP / "install.py"), "--help"], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0)
        self.assertIn("--no-code", r.stdout)


if __name__ == "__main__":
    unittest.main()
