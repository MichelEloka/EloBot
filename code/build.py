"""Fabrique bin/elobot-code (.exe sous Windows) : OpenCode 2.6.7, plus les changements d'EloBot (dossier changes/).

    python build.py [--source DOSSIER]

Il faut git et Node.js. Tout ce qui est téléchargé reste dans WORK (AppData/Local/elobot-build sous Windows, ~/.cache/elobot-build ailleurs),
que tu peux supprimer après : le programme n'en a pas besoin. Ce dossier est à part parce que Bun échoue dès qu'un accent se trouve dans son chemin.
--source : une copie d'OpenCode 2.6.7 déjà là. La page web est à part, dans web/ : web.py la prépare.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
VERSION, COMMIT, BUN = "2.6.7", "e78283a2217c8c7501c5b45a4687ab1781f8e8c2", "1.4.4"
WORK = Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".cache") / "elobot-build"
EXE = "elobot-code" + (".exe" if os.name == "nt" else "")


def say(text: str) -> None:
    print(f"\n● {text}", flush=True)


def run(*cmd, cwd=None, env=None) -> None:
    exe = shutil.which(str(cmd[0])) or sys.exit(f"{cmd[0]} est introuvable : installe-le, puis recommence.")
    if subprocess.call([exe, *map(str, cmd[1:])], cwd=cwd, env=env):
        sys.exit(f"Arrêt : « {' '.join(map(str, cmd))} » a échoué.")


def place(made: Path) -> Path:
    """Met le programme dans bin/, même si l'ancien est ouvert."""
    out = HERE / "bin" / EXE
    out.parent.mkdir(exist_ok=True)
    if out.exists():                                  # Windows refuse d'écraser un programme ouvert, mais accepte de le renommer
        out.rename(out.with_name(f"{EXE}.{int(time.time())}.old"))
    shutil.copy2(made, out)
    out.chmod(0o755)
    for old in out.parent.glob(f"{EXE}.*.old"):
        try:
            old.unlink()
        except OSError:
            pass                                      # encore ouvert : supprimé à la prochaine installation
    return out


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    source = Path(sys.argv[sys.argv.index("--source") + 1]).resolve() if "--source" in sys.argv else WORK / "source"
    WORK.mkdir(parents=True, exist_ok=True)
    if not (source / ".git").exists():
        say("Téléchargement des sources d'OpenCode")
        run("git", "clone", "--depth", "1", "--branch", f"v{VERSION}", "https://github.com/anomalyco/opencode.git", source)
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=source, capture_output=True, text=True).stdout.strip()
    if head != COMMIT:
        sys.exit(f"Ces sources ne sont pas OpenCode {VERSION} (commit {head[:10]}) : les changements ne s'y appliquent pas.")

    bun = WORK / "tools" / "node_modules" / ".bin"
    if not shutil.which("bun", path=str(bun)):
        say(f"Téléchargement de Bun {BUN}")
        run("npm", "install", "--prefix", WORK / "tools", "--no-fund", "--no-audit", f"bun@{BUN}")
    env = {**os.environ, "HUSKY": "0", "PATH": str(bun) + os.pathsep + os.environ["PATH"], "PYTHONUTF8": "1",
           "OPENCODE_VERSION": VERSION, "OPENCODE_CHANNEL": "elobot"}
    os.environ["PATH"] = env["PATH"]

    say("Changements d'EloBot")
    run("git", "checkout", "-q", "--", ".", cwd=source)
    run("git", "clean", "-fdq", *(f"packages/{p}/src" for p in ("core", "tui", "cli", "util")), cwd=source)
    for part in sorted((HERE / "changes").glob("p*.py")):
        run(sys.executable, part, ".", cwd=source, env=env)
    say("Bibliothèques")
    run("bun", "install", cwd=source, env=env)
    table = HERE / "changes" / "fr.json"
    run("node", HERE / "changes" / "table.mjs", table, HERE / "changes" / "french.txt")
    run("node", HERE / "changes" / "texts.mjs", "apply", source, table)
    table.unlink()

    say("Fabrication")
    run("bun", "run", "--cwd", "packages/cli", "script/build.ts", "--single", "--skip-install", "--skip-web-ui", cwd=source, env=env)
    made = max((source / "packages/cli/dist").glob(f"cli-*/bin/{EXE}"), key=lambda p: p.stat().st_mtime)
    if VERSION not in subprocess.run([str(made), "--version"], capture_output=True, text=True, encoding="utf-8").stdout:
        sys.exit("Le programme fabriqué ne démarre pas : l'ancien est gardé.")
    say(f"Prêt : {place(made)}")


if __name__ == "__main__":
    main()
