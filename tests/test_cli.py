"""La commande `elobot`, lancée comme le ferait une personne, par le vrai lanceur du système."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests import APP

WIN = sys.platform == "win32"
COMMAND = APP / "bin" / ("elobot.cmd" if WIN else "elobot")


def elobot(*args, command=COMMAND, cwd=None):
    r = subprocess.run([str(command), *args], capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, timeout=120,
                       cwd=cwd or tempfile.gettempdir())
    return r.returncode, r.stdout + r.stderr


class Cli(unittest.TestCase):
    def test_version(self):
        from elobot import __version__
        self.assertEqual(elobot("--version"), (0, f"EloBot {__version__}\n"))

    def test_help_and_lists(self):
        for args, word in ((["help"], "elobot install"), (["harness"], "EloBot Code"), (["status"], "Essai 35B"), (["doctor"], "Disque")):
            with self.subTest(args):
                code, out = elobot(*args)
                self.assertIn(code, (0, 1) if args == ["doctor"] else (0,), out)      # doctor rend 1 tant qu'aucun modèle n'est installé
                self.assertIn(word, out)

    def test_mistyped_command(self):
        code, out = elobot("instal")
        self.assertEqual(code, 1)
        self.assertIn("elobot install", out)

    def test_folder_with_spaces_and_accents(self):
        with tempfile.TemporaryDirectory(prefix="un été ") as folder:
            self.assertEqual(elobot("--version", cwd=folder)[0], 0)

    @unittest.skipIf(WIN, "un lien, comme celui que pose install.sh")
    def test_through_a_link(self):
        with tempfile.TemporaryDirectory() as folder:
            link = Path(folder) / "elobot"
            link.symlink_to(COMMAND)
            self.assertEqual(elobot("--version", command=link)[0], 0)

    @unittest.skipIf(WIN, "les droits d'exécution n'existent pas sous Windows")
    def test_scripts_are_executable(self):
        for name in ("bin/elobot", "install.sh"):
            self.assertTrue(os.access(APP / name, os.X_OK), name)


if __name__ == "__main__":
    unittest.main()
