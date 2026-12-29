"""La fin de l'installation d'EloBot, commune aux trois systèmes. Lancé par install.cmd ou install.sh avec le Python du moteur.

    --no-code      sans EloBot Code (à ajouter plus tard avec : elobot code install)
    --build        fabriquer EloBot Code ici au lieu de le télécharger (il faut git et Node.js)
    --no-path      ne pas ajouter la commande elobot au PATH
    --uninstall    retirer la commande elobot du PATH ; les fichiers restent
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

APP = Path(__file__).resolve().parent
BIN = APP / "bin"
WIN = sys.platform == "win32"
LINK = Path.home() / ".local" / "bin" / "elobot"
FLAGS = ("--no-code", "--build", "--no-path", "--uninstall")


def say(text: str) -> None:
    print(f"● {text}", flush=True)


def packages() -> None:
    """Les paquets Python du moteur, et Textual pour l'interface de terminal, aux versions fixées par PolyStrata."""
    terminal = Path(sys.prefix).parent
    say("Paquets Python")
    code = subprocess.call([sys.executable, "-m", "pip", "install", "--quiet", "--disable-pip-version-check",
                            "-r", str(terminal / "requirements.txt"), "-r", str(terminal / "requirements-monitor.txt")])
    if code:
        sys.exit("Les paquets Python n'ont pas pu être installés : regarde les messages au-dessus.")


def windows_path(add: bool) -> bool:
    """Ajoute bin/ au PATH de l'utilisateur, ou l'en retire. Le reste du PATH n'est pas touché. Rend True s'il a changé."""
    import ctypes
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment", 0, winreg.KEY_READ | winreg.KEY_WRITE) as key:
        try:
            old, kind = winreg.QueryValueEx(key, "Path")
        except FileNotFoundError:
            old, kind = "", winreg.REG_EXPAND_SZ
        same = lambda p: os.path.normcase(os.path.normpath(os.path.expandvars(p))) == os.path.normcase(str(BIN))      # noqa: E731
        parts = [p for p in old.split(";") if p]
        if add == any(same(p) for p in parts):
            return False
        new = ";".join([*parts, str(BIN)] if add else [p for p in parts if not same(p)])
        winreg.SetValueEx(key, "Path", 0, kind, new)
    ctypes.windll.user32.SendMessageTimeoutW(0xFFFF, 0x1A, 0, "Environment", 2, 5000, None)      # les nouveaux terminaux le voient tout de suite
    return True


def unix_path(add: bool) -> bool:
    ours = LINK.is_symlink() and LINK.resolve() == (BIN / "elobot").resolve()
    if add == ours:
        return False
    if not add:
        LINK.unlink()
        return True
    if LINK.exists() and not LINK.is_symlink():
        sys.exit(f"{LINK} existe déjà et n'est pas à EloBot : déplace-le, ou relance avec --no-path.")
    LINK.parent.mkdir(parents=True, exist_ok=True)
    if LINK.is_symlink():                             # une autre copie d'EloBot : celle-ci prend sa place
        LINK.unlink()
    LINK.symlink_to(BIN / "elobot")
    return True


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    args = sys.argv[1:]
    unknown = [a for a in args if a not in FLAGS]
    if unknown:
        print(__doc__)
        return 0 if unknown[0] in ("-h", "--help") else 2
    if "--uninstall" in args:
        done = windows_path(False) if WIN else unix_path(False)
        say("La commande elobot est retirée du PATH." if done else "La commande elobot n'était pas dans le PATH.")
        say(f"Pour tout effacer, supprime le dossier {APP}. Tes discussions et tes réglages sont dans data/.")
        return 0
    packages()
    if "--no-path" not in args:
        done = windows_path(True) if WIN else unix_path(True)
        say("La commande elobot est prête" + (", dans un nouveau terminal." if WIN and done else "."))
        if not WIN and str(LINK.parent) not in os.environ.get("PATH", "").split(os.pathsep):
            say(f'Ajoute cette ligne à ton fichier ~/.{"zshrc" if sys.platform == "darwin" else "bashrc"}, puis ouvre un nouveau terminal :\n'
                '    export PATH="$HOME/.local/bin:$PATH"')
    code = 0
    if "--no-code" not in args:
        code = subprocess.call([sys.executable, str(APP / "code" / "get.py"), *(["--build"] if "--build" in args else [])])
        if code:
            say("EloBot Code n'est pas installé, mais tout le reste marche. Pour réessayer : elobot code install")
    print("\nEloBot est installé. La suite, dans un nouveau terminal :\n\n"
          "    elobot doctor      vérifier la carte graphique, la mémoire et le disque\n"
          "    elobot install     choisir et installer un premier modèle (11 Go ou plus)\n"
          "    elobot             l'interface complète\n")
    return code


if __name__ == "__main__":
    sys.exit(main())
