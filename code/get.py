"""Installe EloBot Code : le programme prêt à l'emploi de cette version d'EloBot, sinon il est fabriqué sur ce PC.

    python get.py [--build | --again]

--build : le fabriquer sans rien chercher de prêt (il faut git et Node.js).
--again : le remplacer même s'il est déjà là, à la bonne version.
Les fichiers viennent de la page « Releases » du dépôt et sont comparés à la liste SHA256SUMS de la même version.
"""
from __future__ import annotations

import hashlib
import platform
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import build  # noqa: E402
from elobot import REPO, __version__  # noqa: E402

ARCH = {"amd64": "x64", "x86_64": "x64", "arm64": "arm64", "aarch64": "arm64"}.get(platform.machine().lower(), platform.machine())
SYSTEM = f"{ {'win32': 'windows', 'darwin': 'macos'}.get(sys.platform, 'linux') }-{ARCH}"
PROGRAM, PAGE, SUMS = f"elobot-code-{SYSTEM}.zip", "elobot-code-web.zip", "SHA256SUMS"
TAG = f"v{__version__}"
STAMP = HERE / "bin" / "version.txt"                    # la version d'EloBot dont vient le programme installé


def fetch(name: str, folder: Path) -> Path | None:
    """Un fichier de la version ; None s'il n'y est pas. Le dépôt peut être privé : la commande gh, si elle est connectée, y a accès."""
    out = folder / name
    try:
        with urllib.request.urlopen(f"https://github.com/{REPO}/releases/download/{TAG}/{name}", timeout=30) as r, open(out, "wb") as f:
            shutil.copyfileobj(r, f, 1 << 20)
        return out
    except (urllib.error.URLError, OSError):
        out.unlink(missing_ok=True)
    gh = shutil.which("gh")
    if gh and subprocess.run([gh, "release", "download", TAG, "-R", REPO, "-p", name, "-D", str(folder), "--clobber"], capture_output=True).returncode == 0:
        return out if out.is_file() else None
    return None


def download() -> bool:
    with tempfile.TemporaryDirectory(prefix="elobot-") as tmp:
        folder = Path(tmp)
        sums = fetch(SUMS, folder)
        want = dict(reversed(line.split(maxsplit=1)) for line in sums.read_text().splitlines() if line.strip()) if sums else {}
        if PROGRAM not in want or PAGE not in want:
            build.say(f"Pas de programme prêt pour ce système ({SYSTEM}) dans la version {TAG}.")
            return False
        for name in (PROGRAM, PAGE):
            build.say(f"Téléchargement de {name}")
            got = fetch(name, folder)
            if got is None:
                build.say("Le téléchargement a échoué.")
                return False
            if hashlib.sha256(got.read_bytes()).hexdigest() != want[name]:
                sys.exit(f"{name} ne correspond pas à sa somme SHA-256 : rien n'est installé.")
        with zipfile.ZipFile(folder / PROGRAM) as z:
            z.extract(build.EXE, folder)
        build.place(folder / build.EXE)
        new = HERE / "web.new"
        shutil.rmtree(new, ignore_errors=True)
        with zipfile.ZipFile(folder / PAGE) as z:
            z.extractall(new)
        shutil.rmtree(HERE / "web", ignore_errors=True)
        new.rename(HERE / "web")
    return True


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    here = (HERE / "bin" / build.EXE).is_file() and (HERE / "web" / "index.html").is_file()
    if here and STAMP.is_file() and STAMP.read_text() == TAG and not {"--build", "--again"} & set(sys.argv):
        build.say(f"EloBot Code est déjà là, à la version {TAG}.")
        return 0
    if "--build" in sys.argv or not download():
        missing = [t for t in ("git", "node", "npm") if not shutil.which(t)]
        if missing:
            build.say(f"Pour fabriquer EloBot Code sur ce PC, installe d'abord : {', '.join(missing)} (Node.js : https://nodejs.org).")
            return 1
        for script in ("build.py", "web.py"):
            code = subprocess.call([sys.executable, str(HERE / script)])
            if code:
                return code
    STAMP.write_text(TAG)
    build.say("EloBot Code est installé : elobot code")
    return 0


if __name__ == "__main__":
    sys.exit(main())
