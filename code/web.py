"""Prépare web/ : la page web d'OpenCode 2.6.7 (celle livrée dans son programme officiel), au nom et aux couleurs d'EloBot.

    python web.py [PROGRAMME]

Sans argument, le programme officiel est téléchargé (114 Mo) puis effacé. Sinon, PROGRAMME est un opencode 2.6.7 déjà sur le PC. Il est seulement
lu, et la page est la même dans tous : celui d'un autre système convient aussi.
Le code de la page n'est pas modifié : ses textes, ses thèmes et ses icônes sont des fichiers à part ; changes/webpatch.py s'occupe du mot dessiné.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
OUT, LOGO = HERE / "web", HERE.parent / "assets" / "logo.png"
VERSION = "2.6.7"
OFFICIAL = f"https://github.com/anomalyco/opencode/releases/download/v{VERSION}/opencode-darwin-arm64.zip"      # le plus petit
SHA256 = "d9e33dc8611784f98bfdf290a43fa3cd08c6c3da81e241bea583fe09c728ce51"
sys.path.insert(0, str(HERE / "changes"))

from webpatch import patch  # noqa: E402


def brand(text: str) -> str:
    """EloBot Code partout, sauf pour les services en ligne d'OpenCode, sa marque et ses licences."""
    if "Anomaly" in text or "open source suivants" in text or "following open source" in text:
        return text
    text = re.sub(r"\bOpenCode\b(?! (Go|Console|Zen|Desktop|Beta|Stable|V2)\b)", "EloBot Code", text)
    return re.sub(r"\bopencode2?(?= (pair|serve|service|mcp)\b)", "elobot code", text)


def walk(value):
    if isinstance(value, dict):
        return {k: walk(v) for k, v in value.items()}
    if isinstance(value, list):
        return [walk(v) for v in value]
    return brand(value) if isinstance(value, str) else value


# nom de la couleur : (sombre, claire). Les transparences (« alpha-… ») et les couleurs des agents restent celles d'origine.
COLOURS = {
    "background-bg-base": ("#0e162b", "#fafcff"), "background-bg-deep": ("#0a1020", "#f0f5ff"), "background-bg-layer-01": ("#121c35", "#edf3fd"),
    "background-bg-layer-02": ("#1a2543", "#e2eafa"), "background-bg-layer-03": ("#263658", "#d3def3"), "background-bg-layer-04": ("#3a4a70", "#b9c8e6"),
    "background-bg-contrast": ("#2f6bff", "#2458d6"), "background-bg-accent": ("#2f6bff", "#2458d6"), "background-bg-button-neutral": (None, "#edf3fd"),
    "background-bg-icon-button-contrast": ("#4f8dff", "#2f6bff"), "background-bg-inverse": ("#f4f7ff", "#0d1b3a"), "background-bg-code-path": ("#12294f", "#dfeaff"),
    "text-text-base": ("#e8eefc", "#0d1b3a"), "text-text-muted": ("#a3b3d4", "#465984"), "text-text-faint": ("#7485ab", "#66779f"),
    "text-text-accent": ("#7db4ff", "#1f55e6"), "text-text-accent-hover": ("#b5d4ff", "#1741b8"), "text-text-inverse": ("#0a1020", "#fafcff"),
    "text-text-contrast": ("#ffffff", "#ffffff"), "text-text-code-accent": ("#7db4ff", "#1f55e6"), "text-text-code-path": ("#b5d4ff", "#1741b8"),
    "icon-icon-base": ("#b4c2e0", "#3f517b"), "icon-icon-muted": ("#7485ab", "#5f7097"), "icon-icon-faint": ("#4a5c86", "#a3b3d4"),
    "icon-icon-contrast": ("#ffffff", "#ffffff"), "icon-icon-inverse": ("#0a1020", "#fafcff"), "icon-icon-accent": ("#5db2ff", "#2f6bff"),
    "icon-icon-accent-hover": ("#b5d4ff", "#1741b8"), "border-border-inverse": ("#d3def3", "#263658"), "border-border-focus": ("#4f8dff", "#2f6bff"),
    "state-bg-info": ("#12294f", "#dfeaff"), "state-fg-info": ("#7db4ff", "#1f55e6"), "state-border-info": ("#1f3f8f", "#b5d0ff"),
    "state-bg-success": ("#10302f", "#dcf5ea"), "state-fg-success": ("#5eead4", "#0f7a5a"), "state-border-success": ("#1d5c55", "#a5e0c8"),
    "state-bg-danger": ("#361a2b", "#fde4ea"), "state-fg-danger": ("#fb7185", "#c0264b"), "state-border-danger": ("#7f2d45", "#f7b6c5"),
    "state-bg-warning": ("#33270e", "#fbf0d6"), "state-fg-warning": ("#fbbf24", "#8a5a00"), "state-border-warning": ("#6b5215", "#ecd394"),
    "agent-build-solid": ("#5db2ff", "#2458d6"), "agent-plan-solid": ("#b79bff", "#6b3fd6"),
    "illustration-illustration-layer-01": ("#1a2543", "#d3def3"), "illustration-illustration-layer-02": ("#263658", "#b9c8e6"),
    "illustration-illustration-layer-03": ("#3a4a70", "#a3b3d4"),
    "blue-400": ("#7db4ff", "#5db2ff"), "blue-500": ("#4f8dff", "#4f8dff"), "blue-700": ("#2f6bff", "#2458d6"), "blue-1100": ("#162c5f", "#0f2352"),
    "grey-300": ("#d3def3", "#d3def3"), "grey-500": ("#8595ba", "#8595ba"), "grey-700": ("#4a5c86", "#5f7097"), "grey-800": ("#263658", "#3f517b"),
    "text-stronger": ("#f4f7ff", "#0d1b3a"), "text-strong": ("#e8eefc", "#0d1b3a"), "text-base": ("#b4c2e0", "#3f517b"), "text-weak": ("#8595ba", "#5f7097"),
    "background-stronger": ("#0e162b", "#fafcff"), "surface-raised-stronger-non-alpha": ("#121c35", "#ffffff"), "surface-raised-base-hover": ("#1a2543", "#e2eafa"),
    "icon-base": ("#5db2ff", "#2f6bff"), "icon-weak-base": ("#3a4a70", "#a3b3d4"), "icon-warning-base": ("#fbbf24", "#b7791f"), "icon-interactive-base": ("#2f6bff", "#2f6bff"),
    "syntax-comment": ("#8595ba", "#64759c"), "syntax-string": ("#6ee7b7", "#17804f"), "syntax-keyword": ("#b79bff", "#7a3fe0"), "syntax-primitive": ("#7db4ff", "#1f55e6"),
    "syntax-property": ("#ff9db0", "#c22a4a"), "syntax-type": ("#f3cf80", "#8a6400"), "syntax-constant": ("#67d6f0", "#0b7a94"), "syntax-punctuation": ("#b4c2e0", "#3f517b"),
    "syntax-operator": ("#67d6f0", "#0b7a94"), "syntax-regexp": ("#b4c2e0", "#3f517b"), "syntax-info": ("#7db4ff", "#1f55e6"), "syntax-variable": ("#e8eefc", "#0d1b3a"),
    "syntax-diff-add": ("#5eead4", "#17804f"), "syntax-diff-delete": ("#fb7185", "#c0264b"),
}


def put(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8", newline="\n")


def official(folder: Path) -> Path:
    """Le programme officiel d'OpenCode, vérifié."""
    print(f"● Téléchargement de la page d'OpenCode {VERSION}", flush=True)
    pack = folder / "opencode.zip"
    with urllib.request.urlopen(OFFICIAL, timeout=60) as r, open(pack, "wb") as f:
        shutil.copyfileobj(r, f, 1 << 20)
    if hashlib.sha256(pack.read_bytes()).hexdigest() != SHA256:
        sys.exit("Le fichier téléchargé n'est pas celui attendu : rien n'est changé.")
    with zipfile.ZipFile(pack) as z:
        return Path(z.extract("opencode", folder))


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if len(sys.argv) < 2:
        with tempfile.TemporaryDirectory(prefix="elobot-") as tmp:
            return make(official(Path(tmp)))
    exe = Path(sys.argv[1])
    said = subprocess.run([str(exe), "--version"], capture_output=True, text=True, encoding="utf-8", stdin=subprocess.DEVNULL).stdout
    if VERSION not in said:
        sys.exit(f"Il faut OpenCode {VERSION}, et non : {said.strip() or exe}")
    make(exe)


def make(exe: Path) -> None:
    new = OUT.with_name("web.new")
    shutil.rmtree(new, ignore_errors=True)
    if subprocess.call([shutil.which("node") or sys.exit("Node.js est introuvable."), str(HERE / "changes" / "webget.mjs"), str(exe), str(new)]):
        sys.exit("La page web n'a pas pu être lue.")

    for f in (new / "i18n").glob("*.json"):
        put(f, json.dumps(walk(json.loads(f.read_text(encoding="utf-8"))), ensure_ascii=False, separators=(",", ":")))
    themes = json.loads((new / "themes.json").read_text(encoding="utf-8"))
    own = next(t for t in themes if t["id"] == "espresso")               # le programme connaît ses thèmes par leur nom : celui-ci laisse sa place au nôtre
    own.update(id="elobot", name="EloBot")
    for n, mode in enumerate(("dark", "light")):
        own[mode].update({k: v[n] + "ff" for k, v in COLOURS.items() if v[n]})
    put(new / "themes.json", json.dumps(themes, separators=(",", ":")))

    page = (new / "index.html").read_text(encoding="utf-8")
    page = page.replace("<title>OpenCode</title>", "<title>EloBot Code</title>").replace('app-title" content="OpenCode"', 'app-title" content="EloBot Code"')
    page = page.replace('<html lang="en">', '<html lang="fr">').replace('content="#fafafa"', 'content="#f3f7ff"').replace('content="#080808"', 'content="#0a1020"')
    for a, b in (("--bg-deep:#fafafa;--bg-surface:#fcfcfc;--border:#e5e5e5", "--bg-deep:#f3f7ff;--bg-surface:#fafcff;--border:#d3def3"),
                 ("--bg-deep:#080808;--bg-surface:#151515;--border:#262626", "--bg-deep:#0a1020;--bg-surface:#0e162b;--border:#1a2543")):
        page = page.replace(a, b)
    # à la première visite, notre thème est choisi ; ensuite, c'est le choix de l'utilisateur qui compte
    first = 'try{const k="opencode.global.dat:rune.settings";if(!localStorage.getItem(k))localStorage.setItem(k,\'{"theme":"elobot"}\')}catch{}'
    put(new / "boot.js", first + ";\n" + (new / "boot.js").read_text(encoding="utf-8"))
    put(new / "index.html", page)
    wasm = new / "app_bg.wasm"
    wasm.write_bytes(patch(wasm.read_bytes()))
    m = json.loads((new / "manifest.webmanifest").read_text(encoding="utf-8"))
    m.update(name="EloBot Code", short_name="EloBot Code", background_color="#f3f7ff", theme_color="#f3f7ff")
    m["user_preferences"] = {"color_scheme_dark": {"background_color": "#0a1020", "theme_color": "#0a1020"}}
    m["shortcuts"] = [{"name": "Nouvelle session", "short_name": "Nouvelle", "url": "./"}]
    put(new / "manifest.webmanifest", json.dumps(m, ensure_ascii=False))

    logo = Image.open(LOGO).convert("RGBA")
    for f in (new / "icons").glob("*.png"):
        size = Image.open(f).width
        if f.stem.startswith(("maskable", "apple")):                      # le système découpe ces icônes : le bleu va jusqu'au bord
            back = Image.new("RGBA", (size, size), "#2f6bff")
            inner = logo.resize((round(size * .86),) * 2, Image.LANCZOS)
            back.alpha_composite(inner, ((size - inner.width) // 2,) * 2)
            back.convert("RGB").save(f)
        else:
            logo.resize((size, size), Image.LANCZOS).save(f)
    # le navigateur garde les fichiers d'une version : la nôtre a la sienne
    old = re.search(r"boot\.js\?v=([0-9a-f]{12})", page)[1]
    mine = hashlib.sha256(b"".join(f.read_bytes() for f in sorted(new.rglob("*")) if f.is_file())).hexdigest()[:12]
    for f in new.rglob("*"):
        if f.suffix in (".html", ".js", ".json", ".webmanifest") and old in (text := f.read_text(encoding="utf-8")):
            put(f, text.replace(old, mine))
    if OUT.exists():
        shutil.rmtree(OUT)
    new.rename(OUT)
    print(f"Prêt : {OUT}")


if __name__ == "__main__":
    main()
