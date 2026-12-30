"""Ce que le terminal, la page web et la commande `elobot` partagent : dossiers, serveur, modèles installés, conversations."""
from __future__ import annotations

import http.client
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

WIN, MAC = sys.platform == "win32", sys.platform == "darwin"
APP = Path(__file__).resolve().parents[1]
WEB = APP / "web"
DATA = Path(os.environ.get("ELOBOT_DATA") or APP / "data")
CHATS = DATA / "chats"
ANTCHONK = DATA / "antchonk"                          # tout ce qu'EloBot installe pour ce moteur : le programme, ses modèles, leurs réglages


class EloError(Exception):
    """Un problème à montrer tel quel à la personne."""


# ------------------------------------------------------------------------------------------------ fichiers

def read_json(path: Path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return default


def write_json(path: Path, value) -> None:
    """Écrit d'un coup : un arrêt au milieu laisse l'ancien fichier entier."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=1), encoding="utf-8")
    for attempt in range(6):                          # Windows refuse un instant si un autre programme lit le fichier
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if attempt == 5:
                raise
            time.sleep(0.05 * (attempt + 1))


SETTINGS_DEFAULT = {"port": 8081, "last_model": None, "recent": [], "effort": "none", "system": "", "temperature": None, "top_p": None, "top_k": None,
                    "max_tokens": None, "seed": None, "tools": True, "lan": False, "key": "", "animate": True}
SAMPLING = {"temperature": (0.0, 2.0, float), "top_p": (0.01, 1.0, float), "top_k": (1, 64, int), "max_tokens": (16, 262144, int), "seed": (0, 2**31 - 1, int)}
MCP_FILE = DATA / "mcp.json"                          # les outils ajoutés au modèle, au format « mcpServers » de Claude Desktop


def settings() -> dict:
    return {**SETTINGS_DEFAULT, **(read_json(DATA / "settings.json", {}) or {})}


def save_settings(**values) -> dict:
    old = settings()
    new = {**old, **values}
    if values.get("last_model"):                       # les derniers utilisés d'abord : « elobot use qwen4 » reprend la bonne version
        new["recent"] = [i for i in dict.fromkeys([values["last_model"], old["last_model"], *old["recent"]]) if i][:12]
    write_json(DATA / "settings.json", new)
    return new


def sampling() -> dict:
    """Les réglages choisis par la personne, tels qu'une demande au modèle les porte ; rien pour ceux qu'elle n'a pas touchés."""
    st = settings()
    return {**{k: st[k] for k in SAMPLING if st.get(k) is not None}, **({"strata_mcp": True} if st.get("tools") else {})}


def access_key() -> str:
    """La clé demandée aux autres appareils ; vide tant qu'EloBot n'écoute que ce PC."""
    st = settings()
    return st["key"] if st.get("lan") else ""


def lan_address() -> str | None:
    """L'adresse de ce PC sur le réseau de la maison (aucun paquet n'est envoyé)."""
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("192.0.2.1", 9))
            ip = s.getsockname()[0]
        except OSError:
            return None
    return None if ip.startswith("127.") else ip


def set_access(lan: bool) -> dict:
    """Ouvre EloBot aux autres appareils du réseau, avec une clé, ou le referme. Vaut au prochain démarrage du serveur."""
    import secrets
    save_settings(lan=bool(lan), key=(settings()["key"] or secrets.token_urlsafe(18)) if lan else "")
    return access()


def access() -> dict:
    st, ip = settings(), lan_address()
    return {"lan": bool(st["lan"]), "key": st["key"], "address": f"http://{ip}:{port()}" if ip else None,
            "link": f"http://{ip}:{port()}/#cle={st['key']}" if ip and st["lan"] else None, "active": bool(server_state().get("lan"))}


def tools() -> dict:
    """{nom: réglage} des outils ajoutés par la personne."""
    return dict((read_json(MCP_FILE, {}) or {}).get("mcpServers") or {})


def save_tool(name: str, line: str) -> None:
    """Ajoute un outil : une adresse http(s), ou la commande qui le lance."""
    import shlex
    name, line = re.sub(r"[^A-Za-z0-9_-]+", "-", name.strip()).strip("-")[:40], line.strip()
    if not name or not line:
        raise EloError("Donne un nom à l'outil, et son adresse ou sa commande.")
    if re.match(r"https?://", line):
        entry = {"url": line}
    else:
        words = [w.strip('"') for w in shlex.split(line, posix=False)]
        entry = {"command": words[0], "args": words[1:]}
    write_json(MCP_FILE, {"mcpServers": {**tools(), name: entry}})


def delete_tool(name: str) -> None:
    write_json(MCP_FILE, {"mcpServers": {k: v for k, v in tools().items() if k != name}})


def _headers() -> dict:
    key = access_key()
    return {"Content-Type": "application/json", **({"Authorization": f"Bearer {key}"} if key else {})}


# EloBot conduit trois moteurs : PolyStrata (« poly »), Antchonk pour Mistral 5 Nano (« antchonk »), et le Strata installé sur ce PC
# (« strata ») pour les modèles que les autres n'ont pas. Ils ont des paquets Python du même nom : un programme n'en charge jamais
# qu'un, dit par cette variable.
RUN_ENGINE = os.environ.get("ELOBOT_RUN_ENGINE") or "poly"


def _place(name: str, proof: str, *asked) -> Path | None:
    """Le dossier d'un moteur : là où la personne l'a dit, dans EloBot, ou à côté. `proof` : un fichier qu'il contient forcément."""
    return next((Path(p) for p in (*asked, APP / name, APP.parent / name) if p and (Path(p) / proof).is_file()), None)


def engine_root() -> Path:
    """Le dossier `terminal` de PolyStrata, le moteur principal d'EloBot."""
    home = _place("PolyStrata", "terminal/serve/server.py", os.environ.get("ELOBOT_ENGINE"), settings().get("engine"))
    if home is None:
        raise EloError(f"Le moteur PolyStrata est introuvable dans {APP} et à côté. Lance {'install.cmd' if WIN else './install.sh'}, "
                       "ou indique son dossier avec la variable ELOBOT_ENGINE.")
    return home / "terminal"


def antchonk_root() -> Path:
    home = _place("Antchonk", "rtx/engine/antchonk.exe", os.environ.get("ELOBOT_ANTCHONK"), ANTCHONK / "engine")
    if home is None:
        raise EloError("Le moteur Antchonk n'est plus là. Réinstalle ce modèle : il revient avec.")
    return home / "terminal"


def python(engine: str = "poly") -> str:
    if engine == "strata":
        t = strata_root()
        p = t / "python" / ("python.exe" if WIN else "bin/python3")
        p = p if p.exists() else t / ".venv" / ("Scripts/python.exe" if WIN else "bin/python")
        if not p.exists():
            raise EloError(f"Le Python de Strata est introuvable dans {t}.")
        return str(p)
    t = engine_root()
    p = t / ".venv" / ("Scripts/python.exe" if WIN else "bin/python")
    return str(p if p.exists() else sys.executable)


def strata_home() -> Path | None:
    """Le dossier du Strata installé sur ce PC, ou None."""
    base = os.environ.get("ELOBOT_STRATA") or (Path(os.environ["LOCALAPPDATA"]) / "Strata" if os.environ.get("LOCALAPPDATA") else None)
    home = Path(base) if base else None
    return home if home and (home / "terminal" / "current" / "serve" / "server.py").is_file() else None


def strata_root() -> Path:
    home = strata_home()
    if home is None:
        raise EloError("Ce modèle a besoin de Strata, qui n'est pas installé sur ce PC.")
    return home / "terminal" / "current"


def root(engine: str) -> Path:
    """Le dossier du code Python de ce moteur."""
    return {"poly": engine_root, "antchonk": antchonk_root, "strata": strata_root}[engine]()


def engine_env(engine: str) -> dict:
    """L'environnement d'un programme de ce moteur. Celui de Strata a son propre Python : rien d'extérieur ne doit y entrer."""
    env = dict(os.environ, PYTHONUTF8="1", PYTHONUNBUFFERED="1", ELOBOT_RUN_ENGINE=engine)
    if engine == "strata":
        for k in ("PYTHONHOME", "PYTHONPATH", "VIRTUAL_ENV"):
            env.pop(k, None)
        env["PYTHONNOUSERSITE"] = "1"
    return env


def port() -> int:
    return int(os.environ.get("ELOBOT_PORT") or settings()["port"])


def base_url() -> str:
    return f"http://127.0.0.1:{port()}"


# ------------------------------------------------------------------------------------------------ serveur

def call(path: str, body=None, timeout: float = 5.0) -> tuple[int, dict]:
    """(code HTTP, réponse JSON) du serveur local ; code 0 : personne ne répond."""
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(base_url() + path, data=data, headers=_headers())
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"{}")
        except ValueError:
            return e.code, {}
    except (OSError, ValueError, http.client.HTTPException):
        return 0, {}


def error_text(code: int, answer: dict) -> str:
    err = answer.get("error")
    text = err.get("message") if isinstance(err, dict) else err
    return str(text or (f"le serveur a répondu {code}" if code else "le serveur ne répond pas"))


def health(timeout: float = 2.0) -> dict | None:
    """L'état du serveur, None s'il ne répond pas. `id` : le modèle chargé, au sens de installed()."""
    try:
        with urllib.request.urlopen(base_url() + "/health", timeout=timeout) as r:
            h, engine = json.loads(r.read() or b"{}"), r.headers.get("X-EloBot-Engine") or "poly"
    except (OSError, ValueError, http.client.HTTPException):
        return None
    if h.get("service") != "strata":
        return None
    return {**h, "engine": engine, "id": model_id(h.get("model") or "", engine)}


def model_id(name: str, engine: str) -> str:
    """Le même modèle peut être installé dans deux moteurs : celui de Strata porte @strata."""
    return f"{name}@strata" if engine == "strata" else name


def server_state() -> dict:
    return read_json(DATA / "server.json", {}) or {}


def process(state: dict | None):
    """Le programme noté dans `state`, s'il tourne encore (même numéro et même heure de départ), sinon None."""
    import psutil
    try:
        p = psutil.Process(int(state["pid"]))
        return p if abs(p.create_time() - float(state["created"])) < 2 and p.is_running() else None
    except (KeyError, ValueError, TypeError, psutil.Error):
        return None


def _own_process():
    """Le serveur qu'EloBot a lancé, ou None."""
    return process(server_state())


def starting() -> bool:
    return _own_process() is not None and health(timeout=1.0) is None


def start_server(model: dict, foreground: bool = False):
    """Lance le serveur d'EloBot avec ce modèle. En arrière-plan il survit à la fermeture du terminal."""
    import psutil
    engine = model.get("engine") or "poly"
    t = root(engine)
    cmd = [python(engine), "-X", "utf8", str(APP / "elobot" / "serve.py"), "--engine", "strata", "--config", model["config"], "--port", str(port())]
    env, st = engine_env(engine), settings()
    env.pop("STRATA_API_KEY", None)
    if st["lan"] and st["key"]:                       # jamais ouvert au réseau sans clé
        cmd += ["--host", "0.0.0.0"]
        env["STRATA_API_KEY"] = st["key"]
    save_settings(last_model=model["id"])
    if foreground:
        return subprocess.call(cmd, cwd=str(t), env=env)
    DATA.mkdir(parents=True, exist_ok=True)
    log = open(DATA / "server.log", "w", encoding="utf-8")
    flags = (subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP) if WIN else 0
    p = subprocess.Popen(cmd, cwd=str(t), env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                         creationflags=flags, start_new_session=not WIN)
    log.close()
    write_json(DATA / "server.json", {"pid": p.pid, "created": psutil.Process(p.pid).create_time(), "model": model["id"], "port": port(), "lan": "--host" in cmd})
    return p


def launch_apart(args: list[str]) -> None:
    """Lance une commande elobot qui vit sans nous (elle peut arrêter le serveur qui l'a demandée)."""
    flags = (subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP) if WIN else 0
    env = {**engine_env("poly"), "PYTHONPATH": str(APP)}
    with open(DATA / "use.log", "w", encoding="utf-8") as log:
        subprocess.Popen([python(), "-X", "utf8", "-m", "elobot", *args], cwd=str(APP), env=env, stdin=subprocess.DEVNULL, stdout=log,
                         stderr=subprocess.STDOUT, creationflags=flags, start_new_session=not WIN)


def log_tail(lines: int = 12) -> str:
    try:
        text = (DATA / "server.log").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
    return "\n".join(text.strip().splitlines()[-lines:])


def wait_ready(process=None, timeout: float = 420.0, tick=None) -> dict:
    """Attend que le modèle réponde. `tick(secondes)` est appelé régulièrement. EloError si le serveur s'arrête."""
    t0 = time.time()
    while True:
        h = health(timeout=1.5)
        if h and h.get("loaded"):
            return h
        alive = process.poll() is None if process is not None else _own_process() is not None
        if not alive and not h:
            raise EloError("Le serveur s'est arrêté pendant le démarrage :\n" + log_tail())
        if time.time() - t0 > timeout:
            raise EloError(f"Le modèle n'est toujours pas prêt après {int(timeout)} secondes. Journal : {DATA / 'server.log'}")
        if tick:
            tick(time.time() - t0)
        time.sleep(0.4)


def ensure_model(model: dict | None = None, tick=None) -> dict:
    """Un serveur prêt, avec `model` si on en demande un : démarre, attend ou change de modèle selon le cas."""
    h = health()
    if h is None and _own_process() is not None:
        h = wait_ready(tick=tick)
    if h is None:
        model = model or default_model()
        return wait_ready(start_server(model), tick=tick)
    if model is None or (h["id"] == model["id"] and h.get("loaded")):
        if h.get("loaded"):
            return h
        model = model or find_model(h["id"])
    return switch(model, tick=tick)


def switch(model: dict, tick=None) -> dict:
    """Change le modèle du serveur en marche (l'ancien est retiré de la carte d'abord). Seul PolyStrata en change sans redémarrer."""
    import threading
    if {model.get("engine"), (health() or {}).get("engine")} != {"poly"}:
        stop_server()
        return wait_ready(start_server(model), tick=tick)
    out: dict = {}

    def go():
        out["r"] = call("/api/models/load", {"model": model["id"]}, timeout=900)
    th = threading.Thread(target=go, daemon=True)
    t0 = time.time()
    th.start()
    while th.is_alive():
        th.join(0.4)
        if tick:
            tick(time.time() - t0)
    code, answer = out.get("r", (0, {}))
    if code != 200:
        raise EloError("Changement de modèle refusé : " + error_text(code, answer))
    save_settings(last_model=model["id"])
    return health() or {}


def restart(tick=None) -> dict:
    """Relance le même modèle, pour qu'un réglage soit pris en compte."""
    h = health()
    model = find_model(h["id"]) if h else default_model()
    stop_server()
    return wait_ready(start_server(model), tick=tick)


def stop_server(timeout: float = 25.0) -> str:
    """Arrête le serveur d'EloBot. Un serveur lancé autrement n'est pas touché."""
    import psutil
    p = _own_process()
    if p is None:
        if health():
            raise EloError(f"Un serveur tourne sur le port {port()}, mais EloBot ne l'a pas lancé : "
                           "arrête-le dans sa propre fenêtre (Ctrl+C).")
        return "Aucun serveur EloBot ne tourne."
    me, job = psutil.Process(), process(read_json(DATA / "install.json"))
    keep = {me, *me.parents()}                        # lancés par le serveur lui-même (page web, « Utiliser »), nous ne sommes pas à arrêter
    if job:                                           # ni l'installation lancée depuis la page : elle continue sans lui
        keep |= {job, *job.children(recursive=True)}
    children = [c for c in p.children(recursive=True) if c not in keep]
    call("/elobot/api/shutdown", {}, timeout=10)
    try:
        p.wait(timeout)
    except psutil.TimeoutExpired:
        p.terminate()
        psutil.wait_procs([p], timeout=10)
    _gone, left = psutil.wait_procs(children, timeout=8)
    for c in left:                                    # le programme du modèle doit rendre la mémoire de la carte
        try:
            c.kill()
        except psutil.Error:
            pass
    try:
        (DATA / "server.json").unlink()
    except OSError:
        pass
    return "EloBot est arrêté, la mémoire de la carte graphique est libérée."


# ------------------------------------------------------------------------------------------------ modèles installés

def _registry():
    t = str(engine_root())
    if t not in sys.path:
        sys.path.insert(0, t)
    from serve import models
    return models


def _poly_models() -> list[dict]:
    rows = []
    for e in _registry().discover(engine_root()):
        cfg = read_json(Path(e["config"]), {}) or {}
        rows.append({"id": e["id"], "title": cfg.get("display_name") or e.get("display_name") or e["id"], "config": e["config"],
                     "ok": e["status"] != "unavailable", "problem": e.get("problem"), "context": e.get("context"),
                     "images": bool(e.get("multimodal")), "quant": e.get("quantization"),
                     "engine": "poly"})
    return rows


_poly_seen: tuple = (0.0, [])


def _poly_models_apart() -> list[dict]:
    """La même liste, lue par un programme à part : celui-ci a déjà chargé les paquets d'un autre moteur, qui portent les mêmes noms."""
    global _poly_seen
    if time.time() - _poly_seen[0] > 3:
        r = subprocess.run([python(), "-X", "utf8", str(Path(__file__).resolve()), "poly"], capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=60, env=engine_env("poly"), creationflags=subprocess.CREATE_NO_WINDOW if WIN else 0)
        try:
            _poly_seen = (time.time(), json.loads(r.stdout))
        except ValueError:
            return _poly_seen[1]
    return _poly_seen[1]


def _missing(files) -> str | None:
    gone = next((a for a in files if os.path.isabs(a) and not os.path.exists(a)), None)
    return f"un fichier du modèle manque ({gone})" if gone else None


def _antchonk_models() -> list[dict]:
    rows = []
    for f in sorted(ANTCHONK.glob("nemochonk-*.json")):
        c = read_json(f) or {}
        if "exe" not in c:                            # <nom>.shared-settings.json, que le serveur écrit à côté
            continue
        options, quant = [*c["args"], *c["user_args"]], f.stem.removeprefix("nemochonk-").upper()
        problem = _missing([c["exe"], c["tokenizer"], *c["lib_dirs"], *options, *c["env"].values()])      # dont le profil d'usage : sans lui, le moteur est lent sans le dire
        rows.append({"id": f.stem, "title": f"{NAMES['nemochonk']} {quant}", "config": str(f), "ok": problem is None, "problem": problem,
                     "context": c["ctx"], "images": "--vision" in options, "quant": quant, "engine": "antchonk"})
    return rows


def _strata_models() -> list[dict]:
    """Les modèles installés dans Strata, avec leurs derniers réglages (ceux de `strata launch` s'il y en a)."""
    home = strata_home()
    if home is None:
        return []
    saved: dict = {}
    for f in (home / "launch").glob("*.json"):
        if f.name.endswith((".choices.json", ".tune.json")):
            continue
        c = read_json(f)
        if isinstance(c, dict) and c.get("model_name") and isinstance(c.get("args"), list) and f.stat().st_mtime > saved.get(c["model_name"], (0,))[0]:
            saved[c["model_name"]] = (f.stat().st_mtime, f, c)
    rows = []
    for f in sorted((home / "install").glob("strata-*.json")):
        c = read_json(f)
        if not isinstance(c, dict) or not c.get("exe") or not isinstance(c.get("args"), list):
            continue
        name = str(c.get("model_name") or f.stem.removeprefix("strata-"))
        _t, config, c = saved.get(name, (0, f, c))
        args = [str(a) for a in c["args"]]
        ctx = next((args[i + 1] for i, a in enumerate(args[:-1]) if a in ("--max-context", "--ctx")), "")
        problem = _missing(args)
        quant = re.search(r"((?:ud-)?i?q\d[a-z0-9_]*|sq-\d+|nvfp4|compact|balanced|ultra|gyro-[a-z])$", name, re.I)
        rows.append({"id": model_id(name, "strata"), "title": f"{name} (moteur Strata)", "config": str(config), "base_config": str(f),
                     "ok": problem is None, "problem": problem,
                     "context": int(ctx) if ctx.isdigit() else None, "images": bool(c.get("vision")) or "--vision" in args,
                     "quant": quant.group(1).upper() if quant else None, "engine": "strata"})
    return rows


def installed() -> list[dict]:
    """Les modèles installés dans tous les moteurs, le dernier utilisé d'abord."""
    last = settings().get("last_model")
    rows = [*(_poly_models() if RUN_ENGINE == "poly" else _poly_models_apart()), *_antchonk_models(), *_strata_models()]
    return sorted(rows, key=lambda r: (r["id"] != last, r["engine"] != "poly", r["id"]))


def fr(x: float, digits: int = 1) -> str:
    """Un nombre écrit à la française : 7,3."""
    return f"{x:.{digits}f}".replace(".", ",")


def _plain(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def find_model(name: str, launch: bool = False) -> dict:
    """Le modèle installé que `name` désigne : son nom exact, ou un bout de nom qui n'en désigne qu'un seul.
    `launch` : pour le lancer ; si plusieurs vont, le dernier utilisé. Pour supprimer ou régler, il faut être précis."""
    rows, recent = installed(), settings().get("recent") or []
    want = _plain(name)
    if not want:
        raise EloError("Donne le nom d'un modèle.")
    for test in (lambda r: want in (_plain(r["id"]), _plain(r["title"])),
                 lambda r: _plain(r["id"]).startswith(want), lambda r: want in _plain(r["id"]) or want in _plain(r["title"])):
        hits = [r for r in rows if test(r)]
        if len(hits) > 1:                             # le même modèle dans deux moteurs : celui d'EloBot d'abord
            hits = [r for r in hits if r.get("engine") != "strata"] or hits
        if len(hits) > 1 and launch:
            hits = [next((r for i in recent for r in hits if r["id"] == i), None)] if any(r["id"] in recent for r in hits) else hits
        if len(hits) == 1:
            return hits[0]
        if hits:
            raise EloError(f"« {name} » désigne plusieurs modèles : " + ", ".join(r["id"] for r in hits))
    have = ", ".join(r["id"] for r in rows) or "aucun"
    raise EloError(f"Le modèle « {name} » n'est pas installé. Installés : {have}.\nPour en ajouter un : elobot install")


def default_model() -> dict:
    rows = [r for r in installed() if r["ok"]]
    if not rows:
        raise EloError("Aucun modèle n'est installé. Lance : elobot install")
    return rows[0]


NAMES = {"nemochonk": "Mistral 5 Nano"}              # les modèles dont le fichier ne porte pas le nom que les gens connaissent


def short_title(model_id: str) -> str:
    """Un nom court pour l'écran : « Qwen4 35B » plutôt que qwen4-35b-a3b-gsq-rco-q3_k."""
    name, _, engine = (model_id or "").partition("@")
    name = NAMES.get(name.split("-")[0].lower(), name)
    m = re.match(r"^([a-z]+[\d.]*(?:-[a-z]+)*?)-(\d+b)\b", name, re.I)
    return (f"{m.group(1).replace('-', ' ').title()} {m.group(2).upper()}" if m else name or "aucun modèle") + (" (Strata)" if engine else "")


# ------------------------------------------------------------------------------------------------ discussion

EFFORTS = {"none": "Rapide", "low": "Léger", "medium": "Profond", "max": "Maximal"}


def stream_chat(messages: list[dict], *, effort: str = "none", stop=None, **fields):
    """Envoie la conversation et rend les morceaux au fur et à mesure : ("lecture", lus, total), ("pensee", texte),
    ("texte", texte), ("outil", événement), ("fin", mesures). `fields` : voir sampling(). `stop()` vrai : on raccroche et le serveur s'arrête d'écrire."""
    body = {"model": "elobot", "messages": messages, "stream": True, "stream_options": {"include_usage": True},
            "return_progress": True, "reasoning_effort": effort, **fields}
    conn = http.client.HTTPConnection("127.0.0.1", port(), timeout=1800)
    try:
        try:
            conn.request("POST", "/v1/chat/completions", json.dumps(body).encode(), _headers())
            r = conn.getresponse()
        except (OSError, http.client.HTTPException) as e:
            raise EloError(f"Le serveur ne répond pas ({e}).") from None
        if r.status != 200:
            try:
                answer = json.loads(r.read() or b"{}")
            except ValueError:
                answer = {}
            raise EloError(error_text(r.status, answer))
        stats: dict = {}
        while True:
            if stop and stop():
                stats["stopped"] = True
                break
            try:
                line = r.readline()
            except (OSError, http.client.HTTPException) as e:
                raise EloError(f"La réponse a été coupée ({e}).") from None
            if not line:
                break
            line = line.strip()
            if not line.startswith(b"data:"):
                continue
            data = line[5:].strip()
            if data == b"[DONE]":
                break
            d = json.loads(data)
            if d.get("error"):
                raise EloError(error_text(500, d))
            pp = d.get("prompt_progress")
            if pp:
                yield "lecture", int(pp.get("processed") or 0), int(pp.get("total") or 0)
            if d.get("strata_mcp"):
                yield "outil", d["strata_mcp"]
            for key in ("usage", "timings"):
                if d.get(key):
                    stats[key] = d[key]
            for c in d.get("choices") or []:
                delta = c.get("delta") or {}
                if delta.get("reasoning_content"):
                    yield "pensee", delta["reasoning_content"]
                if delta.get("content"):
                    yield "texte", delta["content"]
                if c.get("finish_reason"):
                    stats["finish"] = c["finish_reason"]
        yield "fin", stats
    finally:
        conn.close()


BENCH = (("Code", "Écris une fonction Python complète et commentée qui analyse un fichier de log, compte les erreurs par heure et affiche un histogramme en texte. Explique ensuite le code."),
         ("Texte", "Raconte en détail l'histoire d'un pêcheur qui trouve une vieille carte marine. Environ 400 mots."))


def benchmark():
    """La vitesse d'écriture sur deux questions : (nom, tokens par seconde)."""
    for name, prompt in BENCH:
        stats: dict = {}
        for e in stream_chat([{"role": "user", "content": prompt}], effort="none", temperature=0, max_tokens=400):
            if e[0] == "fin":
                stats = e[1]
        yield name, (stats.get("timings") or {}).get("predicted_per_second") or 0


def speed_line(stats: dict) -> str:
    """« 412 tokens · 98 tokens/s » d'après les mesures de fin."""
    t, u = stats.get("timings") or {}, stats.get("usage") or {}
    n, v = t.get("predicted_n") or u.get("completion_tokens"), t.get("predicted_per_second")
    out = [f"{n} tokens"] if n else []
    if v and (n or 0) >= 8:
        out.append(f"{v:.0f} tokens/s")
    return " · ".join(out)


# ------------------------------------------------------------------------------------------------ conversations gardées

CHAT_ID = re.compile(r"[a-z0-9][a-z0-9-]{5,47}\Z")
_index: dict = {}                                     # nom du fichier -> (date, taille, résumé)


def new_chat_id() -> str:
    import secrets
    return time.strftime("%Y%m%d-%H%M%S-") + secrets.token_hex(3)


def _chat_path(cid: str) -> Path:
    if not isinstance(cid, str) or not CHAT_ID.match(cid):
        raise EloError("Numéro de conversation invalide.")
    return CHATS / f"{cid}.json"


def search_chats(text: str, limit: int = 40) -> list[dict]:
    """Les discussions dont le titre ou un message contient `text`, avec le passage trouvé."""
    want, out = " ".join(text.lower().split()), []
    for row in list_chats() if want else []:
        hit = ""
        if want not in row["title"].lower():
            for m in (read_json(CHATS / f"{row['id']}.json") or {}).get("messages") or []:
                body = " ".join(str(m.get("content") or "").split())
                at = body.lower().find(want)
                if at >= 0:
                    hit = ("…" if at > 40 else "") + body[max(0, at - 40):at + len(want) + 60]
                    break
            if not hit:
                continue
        out.append({**row, "hit": hit})
        if len(out) >= limit:
            break
    return out


def list_chats() -> list[dict]:
    out = []
    if not CHATS.is_dir():
        return out
    for f in CHATS.glob("*.json"):
        try:
            st = f.stat()
        except OSError:
            continue
        key = (st.st_mtime_ns, st.st_size)
        if _index.get(f.name, (None,))[0] != key:
            c = read_json(f)
            if not isinstance(c, dict):
                continue
            _index[f.name] = (key, {"id": f.stem, "title": c.get("title") or "Sans titre", "updated": c.get("updated") or st.st_mtime,
                                    "pinned": bool(c.get("pinned")), "count": len(c.get("messages") or []), "model": c.get("model")})
        out.append(_index[f.name][1])
    return sorted(out, key=lambda c: (not c["pinned"], -c["updated"]))


def load_chat(cid: str) -> dict:
    c = read_json(_chat_path(cid))
    if not isinstance(c, dict):
        raise EloError("Cette conversation n'existe plus.")
    return c


def save_chat(chat: dict) -> dict:
    path = _chat_path(chat.get("id") or "")
    if not isinstance(chat.get("messages"), list):
        raise EloError("Conversation illisible.")
    keep = {k: chat.get(k) for k in ("id", "title", "created", "updated", "pinned", "model", "system", "from", "messages")}
    keep["created"] = keep["created"] or time.time()
    keep["updated"] = keep["updated"] or time.time()
    keep["title"] = str(keep["title"] or title_from(chat["messages"]))[:120]
    write_json(path, keep)
    return keep


def export_markdown(chat: dict) -> str:
    """La discussion en Markdown, telle que la page web l'enregistre aussi."""
    out = [f"# {chat.get('title') or 'Discussion'}"]
    for m in chat.get("messages") or []:
        extra = "".join(f"\n\n(fichier joint : {f.get('name')})" for f in m.get("files") or []) if m.get("role") == "user" else ""
        out.append(("## Toi" if m.get("role") == "user" else "## EloBot") + f"\n\n{m.get('content') or ''}{extra}")
    return "\n\n".join(out) + "\n"


def import_markdown(text: str) -> dict:
    """Une discussion enregistrée par EloBot (## Toi / ## EloBot) ou par Strata (## You / ## nom du modèle), gardée et rendue."""
    text = re.sub(r"<details.*?</details>\n*", "", text.replace("\r\n", "\n"), flags=re.S)
    me = re.compile(r"(toi|you|vous|moi|user)$", re.I)
    heads = list(re.finditer(r"^## (.+)$", text, re.M))
    bot = next((h[1] for h in heads if not me.match(h[1].strip())), None)
    cuts = [h for h in heads if h[1] == bot or me.match(h[1].strip())]
    messages = [{"role": "assistant" if h[1] == bot else "user", "content": text[h.end():(cuts[i + 1].start() if i + 1 < len(cuts) else len(text))].strip()}
                for i, h in enumerate(cuts)]
    messages = [m for m in messages if m["content"]]
    if not any(m["role"] == "user" for m in messages):
        raise EloError("Aucune discussion reconnue dans ce fichier.")
    name = re.search(r"^# (.+)$", text, re.M)
    return save_chat({"id": new_chat_id(), "title": name[1] if name else title_from(messages), "messages": messages})


def delete_chat(cid: str) -> None:
    _chat_path(cid).unlink(missing_ok=True)


def title_from(messages: list[dict]) -> str:
    first = next((m.get("content") for m in messages if m.get("role") == "user" and isinstance(m.get("content"), str) and m["content"].strip()), "")
    line = " ".join(first.split())
    return (line[:57].rsplit(" ", 1)[0] + "…") if len(line) > 58 else line or "Nouvelle conversation"


def api_messages(chat: dict) -> list[dict]:
    """La conversation telle que le modèle la reçoit : textes, fichiers joints et images, sans les anciennes réflexions."""
    out = []
    system = chat.get("system") or settings().get("system")
    if system:
        out.append({"role": "system", "content": system})
    for m in chat.get("messages") or []:
        if m.get("role") == "assistant":
            if m.get("content"):
                out.append({"role": "assistant", "content": m["content"]})
            continue
        text = m.get("content") or ""
        for f in m.get("files") or []:
            text += f"\n\nFichier joint « {f.get('name')} » :\n```\n{f.get('text')}\n```"
        images = m.get("images") or []
        out.append({"role": "user", "content": text.strip() if not images else
                    [*({"type": "image_url", "image_url": {"url": u}} for u in images), {"type": "text", "text": text.strip() or "Décris cette image."}]})
    return out


# ------------------------------------------------------------------------------------------------ mesures du PC

def monitor() -> dict | None:
    """Les mesures du serveur (`/metrics`), None quand il ne tourne pas."""
    code, m = call("/metrics", timeout=3)
    return m if code == 200 else None


if __name__ == "__main__" and sys.argv[1:] == ["poly"]:
    _keep, sys.stdout = sys.stdout, sys.stderr
    _rows = _poly_models()
    _keep.write(json.dumps(_rows, ensure_ascii=False))
