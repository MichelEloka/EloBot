"""Le harness d'EloBot (EloBot Code, dans code/), et ceux sur lesquels EloBot se branche : Claude Code, Codex, Copilot, OpenCode, Qwen Code, Cline et les autres.

Les outils en ligne de commande sont lancés avec des réglages à part, dans data/harness/ : leur configuration habituelle
(compte, modèle par défaut, historique) n'est pas modifiée. Seul VS Code demande une entrée dans son propre fichier.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from elobot import core
from elobot.core import DATA, WIN, EloError

HOME = DATA / "harness"
CODE = core.APP / "code"
KEY = core.access_key() or "elobot-local"             # sans accès réseau le serveur n'a pas de clé ; les outils en veulent une, n'importe laquelle


@dataclass
class Target:
    url: str
    model: str
    context: int
    images: bool = True
    others: tuple = ()                                # les autres modèles installés que ce serveur charge à la demande

    @property
    def base(self) -> str:
        return self.url + "/v1"

    def every(self) -> list["Target"]:
        """Ce modèle, puis les autres : de quoi remplir la liste de modèles d'un outil."""
        return [self, *(Target(self.url, m["id"], int(m.get("context") or 32768), m["images"]) for m in self.others)]

    @property
    def output(self) -> int:
        """La plus longue réponse demandée : un huitième du contexte, au moins 4096."""
        return max(4096, self.context // 8)

    @property
    def compact(self) -> int:
        """Quand l'outil doit résumer sa conversation : à 60 % de la place laissée au texte."""
        return int((self.context - self.output) * 0.6)

    @property
    def label(self) -> str:
        quant = re.search(r"-((?:i?q|sq-)\d[a-z0-9_]*)$", self.model, re.I)
        return f"{core.short_title(self.model)}{' ' + quant[1].upper() if quant else ''} (EloBot)"


def target() -> Target:
    """Ce que le serveur en marche sert, sinon ce que servirait le modèle par défaut."""
    h = core.health()
    m = None if h else core.default_model()
    engine, now = (h or m)["engine"], (h or m)["id"]
    others = tuple(r for r in core.installed() if r["ok"] and r["id"] != now and r["engine"] == engine == "poly")   # Strata ne sert qu'un modèle à la fois
    if h:
        return Target(core.base_url(), h.get("model") or "elobot", int(h.get("max_context") or 32768), bool(h.get("images")), others)
    return Target(core.base_url(), m["id"].removesuffix("@strata"), int(m.get("context") or 32768), m["images"], others)


def _put(path: Path, value) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


# ------------------------------------------------------------------------------------------------ un outil = (commande, environnement)

def _elobot(t: Target, exe: str):
    """EloBot Code trouve seul les modèles ; il range ses discussions et ses réglages dans data/code."""
    home = DATA / "code"
    home.mkdir(parents=True, exist_ok=True)
    return [exe], {"ELOBOT_CODE_HOME": str(home), "ELOBOT_URL": t.url, "OPENCODE_WEB_DIR": str(CODE / "web")}


def _claude(t: Target, exe: str):
    env = {"ANTHROPIC_BASE_URL": t.url, "ANTHROPIC_AUTH_TOKEN": KEY, "ANTHROPIC_MODEL": t.model, "ANTHROPIC_SMALL_FAST_MODEL": t.model,
           "ANTHROPIC_DEFAULT_OPUS_MODEL": t.model, "ANTHROPIC_DEFAULT_SONNET_MODEL": t.model, "ANTHROPIC_DEFAULT_HAIKU_MODEL": t.model,
           "CLAUDE_CODE_MAX_CONTEXT_TOKENS": str(t.context), "CLAUDE_CODE_MAX_OUTPUT_TOKENS": str(t.output),
           "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1", "DISABLE_TELEMETRY": "1"}
    f = _put(HOME / "claude" / "settings.json", {"env": env, "model": t.model})
    return [exe, "--settings", str(f), "--model", t.model], env


def _codex_kept(old: str) -> str:
    """Ce que Codex a lui-même noté dans son fichier (dossiers de confiance, bac à sable, thème) : tout sauf nos lignes."""
    table, kept = "", []
    for line in old.splitlines():
        head = re.match(r"\s*\[+\s*([^\]]+?)\s*\]+\s*(#.*)?$", line)
        if head:
            table = head[1]
        if table and not table.startswith("model_providers.elobot"):
            kept.append(line)
    return "\n".join(kept).strip()


def _codex(t: Target, exe: str):
    home = HOME / "codex"
    old = home / "config.toml"
    kept = _codex_kept(old.read_text(encoding="utf-8")) if old.is_file() else ""
    if WIN and not re.search(r"(?m)^\s*\[windows\]", kept):   # sans ce choix, Codex reste en lecture seule sur Windows ; ce bac à sable-ci ne demande pas les droits d'administrateur
        kept = ('[windows]\nsandbox = "unelevated"\n\n' + kept).strip()
    _put(home / "config.toml",
         f'model = "{t.model}"\nmodel_provider = "elobot"\nmodel_context_window = {t.context}\n'
         f"model_auto_compact_token_limit = {t.compact}\ncheck_for_update_on_startup = false\n\n"
         f'[model_providers.elobot]\nname = "EloBot"\nbase_url = "{t.base}"\nwire_api = "responses"\nenv_key = "ELOBOT_API_KEY"\n'
         f"stream_idle_timeout_ms = 600000\n\n{kept}\n")
    return [exe], {"CODEX_HOME": str(home), "ELOBOT_API_KEY": KEY}


def _copilot(t: Target, exe: str):
    f = _put(HOME / "copilot" / "providers.json",
             {"providers": [{"name": "elobot", "type": "openai", "baseUrl": t.base}],
              "models": [{"id": m.model, "provider": "elobot", "maxPromptTokens": m.context - m.output, "maxOutputTokens": m.output} for m in t.every()]})
    return [exe, "--model", f"elobot/{t.model}"], {"COPILOT_PROVIDERS_CONFIG": str(f), "COPILOT_OFFLINE": "true"}


def _opencode(t: Target, exe: str):
    f = _put(HOME / "opencode" / "opencode.json", {
        "$schema": "https://opencode.ai/config.json", "model": f"elobot/{t.model}", "small_model": f"elobot/{t.model}", "share": "disabled",
        "compaction": {"auto": True, "buffer": max(1024, t.context - t.output - t.compact)},
        "providers": {"elobot": {"package": "@opencode/ai/providers/openai-compatible", "name": "EloBot",
                                 "settings": {"baseURL": t.base, "apiKey": KEY},
                                 "models": {m.model: {
                                     "name": m.label, "type": "chat",
                                     "capabilities": {"tools": True, "input": ["text", "image"] if m.images else ["text"], "output": ["text"],
                                                      "reasoning": {"supported": True, "effort": ["low", "medium", "high"], "toggle": True}},
                                     "compatibility": {"reasoningField": "reasoning_content"},
                                     "limit": {"context": m.context, "input": m.context - m.output, "output": m.output}} for m in t.every()}}}})
    # --standalone : OpenCode garde sinon un serveur en arrière-plan, qui ne lit pas ces réglages s'il tournait déjà (aucun modèle EloBot dans la liste)
    return [exe, "--standalone"], {"OPENCODE_CONFIG": str(f)}


def _qwen(t: Target, exe: str):
    return [exe, "--auth-type", "openai", "--openai-base-url", t.base, "--openai-api-key", KEY, "--model", t.model], \
        {"OPENAI_BASE_URL": t.base, "OPENAI_API_KEY": KEY, "OPENAI_MODEL": t.model}


def _cline(t: Target, exe: str):
    data = HOME / "cline"
    data.mkdir(parents=True, exist_ok=True)
    done = core.read_json(data / "elobot.json", {}) or {}
    want = {"base": t.base, "model": t.model}
    if done != want:                                  # une seule fois par modèle : Cline range le fournisseur dans son propre format
        r = subprocess.run([exe, "auth", "--data-dir", str(data), "-p", "openai", "-k", KEY, "-b", t.base, "-m", t.model], capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=90, stdin=subprocess.DEVNULL)
        if r.returncode:
            raise EloError("Cline a refusé les réglages : " + (r.stderr or r.stdout).strip()[-300:])
        _put(data / "elobot.json", want)
    return [exe, "--data-dir", str(data), "-P", "openai", "-m", t.model], {}


def _find_codex() -> str | None:
    """Codex installé seul, sinon celui livré avec l'extension ChatGPT de VS Code (la plus récente)."""
    exe = shutil.which("codex")
    if exe:
        return exe
    hits = []
    for root in (Path.home() / ".vscode" / "extensions", Path.home() / ".cursor" / "extensions"):
        hits += root.glob("openai.chatgpt-*/bin/*/codex" + (".exe" if WIN else ""))
    return str(max(hits, key=lambda p: p.stat().st_mtime)) if hits else None


def _find_elobot() -> str | None:
    exe = CODE / "bin" / ("elobot-code.exe" if WIN else "elobot-code")
    return str(exe) if exe.is_file() else None


APPS = [
    {"id": "elobot", "title": "EloBot Code", "find": _find_elobot, "make": _elobot, "install": f'python "{CODE / "build.py"}"',
     "about": "Le harness d'EloBot : il lit ton projet, écrit le code et lance les commandes.", "aliases": ("elobot-code",)},
    {"id": "claude", "title": "Claude Code", "exe": "claude", "make": _claude, "install": "npm install -g @anthropic-ai/claude-code",
     "about": "L'assistant de code d'Anthropic, dans le terminal.", "aliases": ("claude-code",)},
    {"id": "codex", "title": "Codex", "find": _find_codex, "make": _codex, "install": "npm install -g @openai/codex",
     "about": "L'assistant de code d'OpenAI, dans le terminal.", "aliases": ("codex-cli", "openai")},
    {"id": "copilot", "title": "Copilot CLI", "exe": "copilot", "make": _copilot, "install": "npm install -g @github/copilot",
     "about": "GitHub Copilot dans le terminal, sans compte GitHub.", "aliases": ("copilot-cli", "github-copilot")},
    {"id": "copilot-vscode", "title": "Copilot dans VS Code", "exe": "code", "make": None, "install": "https://code.visualstudio.com",
     "about": "Ajoute EloBot à la liste des modèles du chat de VS Code.", "aliases": ("vscode", "code")},
    {"id": "opencode", "title": "OpenCode", "exe": "opencode", "make": _opencode, "install": "npm install -g opencode-ai",
     "about": "Assistant de code libre, dans le terminal.", "aliases": ()},
    {"id": "qwen", "title": "Qwen Code", "exe": "qwen", "make": _qwen, "install": "npm install -g @qwen-code/qwen-code",
     "about": "L'assistant de code de l'équipe Qwen, fait pour ces modèles.", "aliases": ("qwen-code",)},
    *({"id": i, "title": t, "exe": i, "make": None, "outside": True, "install": u, "about": a, "aliases": ()} for i, t, u, a in (
        ("pi", "Pi", "https://pi.dev", "Petit assistant de code, dans le terminal."),
        ("omp", "Oh My Pi", "https://github.com/can1357/oh-my-pi", "La version enrichie de Pi."),
        ("hermes", "Hermes Agent", "https://hermes-agent.nousresearch.com", "L'agent de Nous Research."),
        ("openclaw", "OpenClaw", "https://openclaw.ai", "Agent personnel, relié à tes messageries."))),
    {"id": "cline", "title": "Cline", "exe": "cline", "make": _cline, "install": "npm install -g cline",
     "about": "Agent de code, dans le terminal.", "aliases": ()},
]


def _exe(app: dict) -> str | None:
    return app["find"]() if app.get("find") else shutil.which(app["exe"])


def apps() -> list[dict]:
    """Les harness connus, et ce qui est installé sur ce PC."""
    return [{"id": a["id"], "title": a["title"], "about": a["about"], "installed": _exe(a) is not None, "install": a["install"],
             "command": "elobot code" if a["id"] == "elobot" else f"elobot {'code' if a['make'] else 'connect'} {a['id']}", "own": a["id"] == "elobot", "terminal": a["make"] is not None, "outside": bool(a.get("outside"))} for a in APPS]


def known(name: str) -> dict | None:
    key = (name or "").strip().lower()
    return next((a for a in APPS if key == a["id"] or key in a["aliases"] or key == a["title"].lower()), None)


def find(name: str) -> dict:
    if app := known(name):
        return app
    raise EloError(f"Harness inconnu : « {name} ». Choix : " + ", ".join(a["id"] for a in APPS))


def prepare(name: str) -> tuple[dict, list[str], dict]:
    """(l'outil, sa commande, l'environnement à ajouter). EloError s'il n'est pas installé."""
    app = find(name)
    exe = _exe(app)
    if exe is None:
        raise EloError(f"{app['title']} n'est pas installé. Pour l'installer : {app['install']}")
    if app["make"] is None:
        raise EloError(f"{app['title']} se branche avec : elobot connect {app['id']}")
    cmd, env = app["make"](target(), exe)
    return app, cmd, env


def run(name: str, args: list[str] = (), cwd: str | None = None) -> int:
    """Ouvre le harness dans ce terminal, branché sur EloBot, et attend sa fin."""
    _app, cmd, env = prepare(name)
    full = {k: v for k, v in os.environ.items() if not re.match(r"(ANTHROPIC|CLAUDE|OPENAI|CODEX|COPILOT|OPENCODE)", k)}
    try:
        return subprocess.call([*cmd, *args], env={**full, **env}, cwd=cwd or None)
    except KeyboardInterrupt:
        return 130


def open_window(name: str, folder: str | None = None) -> str:
    """Ouvre le harness dans une nouvelle fenêtre de terminal (bouton de la page web)."""
    app, _cmd, _env = prepare(name)
    where = Path(folder).expanduser() if folder else Path.home()
    if not where.is_dir():
        raise EloError(f"Ce dossier n'existe pas : {where}")
    if not WIN:
        raise EloError(f"Tape cette commande dans un terminal : elobot code {app['id']}")
    code = [core.python(), "-X", "utf8", "-m", "elobot", "code", app["id"]]
    subprocess.Popen(code, cwd=str(where), env=dict(os.environ, PYTHONPATH=str(core.APP), PYTHONUTF8="1"), creationflags=subprocess.CREATE_NEW_CONSOLE)
    return f"{app['title']} s'ouvre dans une nouvelle fenêtre, dans {where}."


def page() -> str:
    """L'adresse de la page web d'EloBot Code, prête à ouvrir : ce lien connecte le navigateur, une seule fois, dans les 5 minutes."""
    if not (CODE / "web" / "index.html").is_file():
        raise EloError(f'La page web d\'EloBot Code n\'est pas préparée. Lance : python "{CODE / "web.py"}" CHEMIN\\VERS\\opencode.exe')
    _app, cmd, env = prepare("elobot")
    full = {**{k: v for k, v in os.environ.items() if not k.startswith("OPENCODE")}, **env}
    r = subprocess.run([*cmd, "pair"], env=full, cwd=str(Path.home()), stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=60, creationflags=subprocess.CREATE_NO_WINDOW if WIN else 0)
    link = re.search(r"http://(?:127\.0\.0\.1|localhost):\d+/auth/connect/[\w-]+", r.stdout)
    if not link:
        raise EloError("EloBot Code n'a pas donné de lien : " + (r.stderr or r.stdout).strip()[-300:])
    return link[0]


def outside(name: str, write: bool = False) -> str:
    """Pi, Oh My Pi, Hermes et OpenClaw n'acceptent pas de réglages à part : le moteur sait compléter leur fichier (l'ancien est gardé)."""
    app, t = find(name), target()
    if not app.get("outside"):
        raise EloError(f"{app['title']} n'a pas besoin de ce réglage.")
    if write and _exe(app) is None:
        raise EloError(f"{app['title']} n'est pas installé : {app['install']}")
    r = subprocess.run([core.python(), "-X", "utf8", str(core.engine_root() / "strata.py"), "connect", app["id"], "--url", t.url, "--model", t.model,
                        "--context", str(t.context), "--key", KEY, *(["--write", "--yes"] if write else [])], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=60, env=core.engine_env("poly"), cwd=str(core.engine_root()), creationflags=subprocess.CREATE_NO_WINDOW if WIN else 0)
    if r.returncode:
        raise EloError(f"{app['title']} n'a pas pu être réglé : " + (r.stderr or r.stdout).strip()[-400:])
    return r.stdout.strip()


WINDOWS = {"tune": "Le réglage automatique", "update": "La mise à jour"}


def open_command(name: str) -> str:
    """Une commande longue d'EloBot, dans sa propre fenêtre (elle peut arrêter le serveur de la page qui la demande)."""
    if name not in WINDOWS:
        raise EloError("Commande inconnue.")
    if not WIN:
        raise EloError(f"Tape cette commande dans un terminal : elobot {name}")
    subprocess.Popen([core.python(), "-X", "utf8", "-m", "elobot", name], cwd=str(core.APP), creationflags=subprocess.CREATE_NEW_CONSOLE,
                     env={**core.engine_env("poly"), "PYTHONPATH": str(core.APP), "ELOBOT_PAUSE": "1"})
    return f"{WINDOWS[name]} s'ouvre dans une nouvelle fenêtre."


# ------------------------------------------------------------------------------------------------ VS Code

def vscode_file() -> Path:
    if WIN:
        return Path(os.environ["APPDATA"]) / "Code" / "User" / "chatLanguageModels.json"
    if sys.platform == "darwin":
        return Path.home() / "Library/Application Support/Code/User/chatLanguageModels.json"
    return Path.home() / ".config/Code/User/chatLanguageModels.json"


def vscode_entry(t: Target) -> dict:
    return {"name": "EloBot", "vendor": "customendpoint", "apiType": "chat-completions",
            "models": [{"id": m.model, "name": m.label, "url": m.base + "/chat/completions", "toolCalling": True, "vision": m.images,
                        "maxInputTokens": m.context - m.output, "maxOutputTokens": m.output, "thinking": True, "streaming": True} for m in t.every()]}


def connect_vscode(path: Path | None = None) -> str:
    """Ajoute (ou met à jour) l'entrée EloBot de VS Code. Les autres entrées restent, l'ancien fichier est gardé à côté."""
    path = path or vscode_file()
    if not path.parent.is_dir():
        raise EloError("VS Code n'a pas encore été ouvert sur ce PC.")
    rows, backup = [], None
    if path.exists():
        text = path.read_text(encoding="utf-8-sig")
        try:
            rows = json.loads(text) if text.strip() else []
            if not isinstance(rows, list):
                raise ValueError
        except ValueError:
            raise EloError(f"Le fichier {path} contient autre chose que ce qu'EloBot sait compléter : il n'a pas été modifié. "
                           "Ajoute-y cette entrée à la main :\n" + json.dumps(vscode_entry(target()), ensure_ascii=False, indent=2)) from None
    entry = vscode_entry(target())
    if entry in rows:
        return "EloBot est déjà dans la liste des modèles de VS Code."
    if path.exists():
        backup = path.with_name(f"{path.name}.elobot-{time.strftime('%Y%m%d-%H%M%S')}.bak")
        shutil.copy2(path, backup)
    core.write_json(path, [*(r for r in rows if not (isinstance(r, dict) and r.get("name") == "EloBot" and r.get("vendor") == "customendpoint")), entry])
    return ("EloBot est dans la liste des modèles de VS Code. Ouvre le chat, puis choisis « " + entry["models"][0]["name"] + " » dans le menu des modèles."
            + (f"\nAncien fichier gardé : {backup}" if backup else ""))


def generic(t: Target | None = None) -> dict:
    """Les réglages à donner à n'importe quel autre outil."""
    t = t or target()
    return {"openai": t.base, "anthropic": t.url, "key": KEY, "model": t.model, "context": t.context, "output": t.output}
