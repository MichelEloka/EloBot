"""Le serveur d'EloBot : celui du moteur (PolyStrata, Antchonk ou Strata), avec la page d'EloBot à la place de la sienne et quelques routes en plus.

Rien n'est modifié dans le dossier du moteur : la classe qui répond aux requêtes est prolongée ici. Les API que les
harness utilisent (/v1/chat/completions, /v1/responses, /v1/messages) restent exactement celles du moteur.
"""
from __future__ import annotations

import json
import os
import re
import sys
import threading
import time
import traceback
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from elobot import __version__, antchonk, catalog, checks, core, harness  # noqa: E402

ENGINE_ID = core.RUN_ENGINE
sys.path.insert(0, str(core.root(ENGINE_ID)))
if ENGINE_ID == "antchonk":                           # rien ne s'écrit dans son dossier, ni dans celui du Strata de ce PC
    sys.pycache_prefix = str(core.ANTCHONK / "pycache")
    from strata_control import paths  # noqa: E402
    paths.state_base = lambda *_a, **_k: core.ANTCHONK / "state"
from serve import runconfig, server  # noqa: E402

TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".svg": "image/svg+xml",
         ".png": "image/png", ".json": "application/json", ".ico": "image/x-icon", ".woff2": "font/woff2", ".webmanifest": "application/manifest+json"}
CSP = ("default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; font-src 'self'; connect-src 'self'; "
       "frame-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
# l'aperçu d'une page écrite par le modèle : dans un bac à sable, sans réseau et sans accès à EloBot
PREVIEW_CSP = ("sandbox allow-scripts allow-modals; default-src 'none'; script-src 'unsafe-inline' 'unsafe-eval'; style-src 'unsafe-inline'; "
               "img-src data: blob:; font-src data:; media-src data: blob:; frame-ancestors 'self'")
_catalog_lock = threading.Lock()
STARTED = time.time()
NAP = 300                                              # secondes sans tourner : au-delà, le PC a dormi
CARD_LOST = re.compile(r"cudaMemGetInfo|zeroing VRAM")  # ce que répond le moteur, sans s'arrêter, quand la carte a perdu le modèle


def _file(name: str) -> tuple[bytes, str] | None:
    """Un fichier de web/ ; None s'il n'existe pas ou si le chemin sort du dossier."""
    if not re.fullmatch(r"[A-Za-z0-9._/-]{1,120}", name) or ".." in name:
        return None
    f = (core.WEB / name).resolve()
    if not f.is_relative_to(core.WEB.resolve()) or not f.is_file() or f.suffix not in TYPES:
        return None
    return f.read_bytes(), TYPES[f.suffix]


def _state(svc) -> dict:
    h = {"model": svc.model, "loaded": svc.loaded(), "context": svc.reported_ctx(), "images": svc.vision is not None or svc.has_vision()}
    mid = core.model_id(svc.model, ENGINE_ID)
    if h["loaded"] and core.settings().get("last_model") != mid:   # changé depuis la page : c'est lui qui reviendra au prochain démarrage
        core.save_settings(last_model=mid)
    return {**h, "id": mid, "engine": ENGINE_ID, "started": STARTED, "title": core.short_title(mid), "version": __version__, "tools": svc.mcp.status().get("tools", 0) if svc.mcp else 0,
            "image_model": getattr(svc, "images", None) is not None, "settings": {k: core.settings().get(k) for k in ("system", "effort", "tools", *core.SAMPLING)}}


def _models(svc) -> dict:
    # les serveurs des autres moteurs ne servent qu'un modèle et n'ont pas de liste
    now = {e["id"]: e for e in svc.models()} if ENGINE_ID == "poly" else \
        {core.model_id(svc.model, ENGINE_ID): {"current": True, "status": "loaded" if svc.loaded() else "unloaded"}}
    rows = []
    for r in core.installed():
        e = now.get(r["id"], {})
        rows.append({**{k: r[k] for k in ("id", "title", "ok", "problem", "context", "images", "quant", "engine")}, "short": core.short_title(r["id"]),
                     "current": bool(e.get("current")), "status": e.get("status")})
    return {"installed": rows, "install": catalog.install_state()}


def _settings(values: dict) -> dict:
    keep = {}
    if "system" in values:
        keep["system"] = str(values["system"] or "")[:20000]
    if values.get("effort") in core.EFFORTS:
        keep["effort"] = values["effort"]
    if "tools" in values:
        keep["tools"] = bool(values["tools"])
    for name, (low, high, kind) in core.SAMPLING.items():
        if name in values:
            v = values[name]
            keep[name] = None if v in (None, "") else max(low, min(high, kind(float(v))))
    core.save_settings(**keep)
    return {"ok": True}


def _get(svc, path: str, query: dict) -> dict | None:
    if path == "state":
        return _state(svc)
    if path == "models":
        return _models(svc)
    if path == "catalog":
        with _catalog_lock:                           # deux pages ouvertes : une seule lecture du catalogue
            return {**catalog.catalog(fresh="fresh" in query), "install": catalog.install_state()}
    if path == "install":
        return {"install": catalog.install_state()}
    if path == "chats":
        q = (query.get("q") or [""])[0]
        return {"chats": core.search_chats(q) if q.strip() else core.list_chats()}
    if path.startswith("chats/"):
        return core.load_chat(path[6:])
    if path == "connect":
        return {"apps": harness.apps(), "generic": harness.generic()}
    if path == "access":
        return core.access()
    if path == "tools":
        live = {s.get("name"): s for s in (svc.mcp.status().get("servers") or [])} if svc.mcp else {}
        return {"tools": [{"name": n, "what": e.get("url") or " ".join([e.get("command") or "", *(e.get("args") or [])]), "live": live.get(n)}
                          for n, e in core.tools().items()]}
    if path == "check":
        return {"rows": checks.run()}
    return None


def _post(svc, path: str, body: dict) -> dict | None:
    if path == "settings":
        return _settings(body)
    if path == "install":
        return {"install": catalog.start_install(str(body.get("family") or ""), str(body.get("model") or ""), body.get("context") or None,
                                                 bool(body.get("images")))}
    if path == "install/own":
        return {"install": catalog.start_own(str(body.get("path") or ""), body.get("context") or None, bool(body.get("images")))}
    if path == "configure":
        return {"install": catalog.configure(core.find_model(str(body.get("model") or "")), body.get("context") or None, bool(body.get("images")),
                                             bool(body.get("pictures")))}
    if path == "access":
        return core.set_access(bool(body.get("lan")))
    if path == "tools":
        core.save_tool(str(body.get("name") or ""), str(body.get("line") or ""))
        return {"ok": True}
    if path == "tools/delete":
        core.delete_tool(str(body.get("name") or ""))
        return {"ok": True}
    if path == "restart":
        core.launch_apart(["restart"])
        return {"ok": True}
    if path == "terminal":
        return {"message": harness.open_command(str(body.get("command") or ""))}
    if path == "connect/settings":
        return {"text": harness.outside(str(body.get("app") or ""), write=bool(body.get("write")))}
    if path == "install/cancel":
        return {"message": catalog.cancel_install()}
    if path == "removal":
        plan = catalog.removal_plan(core.find_model(str(body.get("model") or "")))
        return {"gb": plan["gb"], "text": catalog.removal_text(plan)}
    if path == "remove":
        return {"message": catalog.remove(core.find_model(str(body.get("model") or "")))}
    if path.startswith("chats/") and path.endswith("/delete"):
        core.delete_chat(path[6:-7])
        return {"ok": True}
    if path.startswith("chats/"):
        return {k: v for k, v in core.save_chat({**body, "id": path[6:]}).items() if k != "messages"}
    if path == "connect/vscode":
        return {"message": harness.connect_vscode()}
    if path == "connect/page":
        return {"url": harness.page()}
    if path == "connect/open":
        return {"message": harness.open_window(str(body.get("app") or ""), str(body.get("folder") or "") or None)}
    if path == "use":                                  # un modèle d'un autre moteur : un programme à part arrête ce serveur et lance l'autre
        model = core.find_model(str(body.get("model") or ""))
        core.launch_apart(["use", model["id"]])
        return {"ok": True, "id": model["id"]}
    if path == "shutdown":
        threading.Thread(target=_shutdown, args=(svc,), daemon=True).start()
        return {"ok": True}
    return None


def _shutdown(svc) -> None:
    """Rend la mémoire de la carte, puis termine comme un Ctrl+C."""
    time.sleep(0.3)
    try:
        svc.unload()
    except Exception:                                  # noqa: BLE001 - on s'arrête de toute façon
        traceback.print_exc()
    import _thread
    _thread.interrupt_main()
    time.sleep(12)
    os._exit(0)


def _watch_sleep(svc) -> None:
    """Une longue veille du PC vide la carte graphique : le modèle est déchargé au réveil, et la question suivante le recharge."""
    last = time.time()
    while True:
        time.sleep(5)
        now = time.time()
        if now - last > NAP:
            try:
                print(f"[elobot] le PC a dormi {(now - last) / 60:.0f} min : {svc.unload()}", flush=True)
            except Exception:                          # noqa: BLE001 - la surveillance continue
                traceback.print_exc()
        last = now


_make_handler, _make_hub, _fatal = server.make_handler, server.hub_from_config, getattr(server.StrataEngine, "_raise_if_fatal_gpu", None)


def raise_if_fatal_gpu(engine, line: str) -> None:
    """Une carte qui a perdu le modèle compte comme une panne du moteur : il est relancé à la demande suivante, au lieu de refuser tout."""
    if not CARD_LOST.search(line):
        return _fatal(engine, line)
    try:
        _fatal(engine, "ERR fatal GPU error: " + line[4:].strip())
    except server.EngineDied:
        lost = server.EngineDied("La carte graphique a perdu le modèle, sans doute pendant une veille du PC. Renvoie ta question : il se recharge.")
        lost.restarts = False                          # sinon le moteur ajoute sa propre explication, en anglais
        raise lost from None


def hub_from_config(cfg, path=None):
    """Les outils ajoutés dans EloBot, en plus de ceux du réglage du modèle."""
    return _make_hub(cfg, path or (str(core.MCP_FILE) if core.tools() else None))


def make_handler(svc):
    base = _make_handler(svc)
    threading.Thread(target=_watch_sleep, args=(svc,), daemon=True).start()
    if ENGINE_ID == "antchonk":
        threading.Thread(target=antchonk.keep_room, args=(lambda: svc.loaded() and svc.status["busy"],), daemon=True).start()
    if ENGINE_ID == "poly":                            # un harness qui nomme un autre modèle installé le fait charger, au lieu d'être refusé
        svc.switch_on_request = True

    class Handler(base):
        def send_response(self, code, message=None):
            super().send_response(code, message)
            self.send_header("X-EloBot-Engine", ENGINE_ID)

        def _send(self, body: bytes, kind: str, csp: str | None = None, cache: str = "no-cache"):
            self.send_response(200)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", cache)
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            if csp:
                self.send_header("Content-Security-Policy", csp)
            self.end_headers()
            self.wfile.write(body)

        def _refused(self, manage: bool, key: bool = True) -> bool:
            """Les routes d'EloBot lisent les conversations et installent des modèles : seulement pour sa propre page (ou un
            programme de ce PC), et ce qui agit sur le PC seulement depuis ce PC."""
            host = self.headers.get("Host") or ""
            origin = self.headers.get("Origin")
            if not server.origin_allowed("http://" + host, None, svc.host_names) or \
                    (origin is not None and origin.partition("://")[2].lower() != host.strip().lower()) or \
                    self.headers.get("Sec-Fetch-Site") in ("cross-site", "same-site"):
                self._json(403, {"error": {"message": "Cette adresse n'est utilisable que depuis la page d'EloBot."}})
                return True
            if manage and self.client_address[0] not in ("127.0.0.1", "::1", "::ffff:127.0.0.1"):
                self._json(403, {"error": {"message": "Cette action n'est possible que depuis le PC où EloBot tourne."}})
                return True
            return key and not self._authorized()

        def _elobot(self, work) -> None:
            try:
                out = work()
            except core.EloError as e:
                self._json(409, {"error": {"message": str(e)}})
            except (ValueError, TypeError) as e:
                self._json(400, {"error": {"message": f"Demande illisible ({e})."}})
            except Exception as e:                     # noqa: BLE001 - la page doit recevoir une réponse
                traceback.print_exc()
                self._json(500, {"error": {"message": f"Erreur d'EloBot : {e}"}})
            else:
                self._json(200, out) if out is not None else self._json(404, {"error": {"message": "Adresse inconnue."}})

        def do_GET(self):
            url = urlsplit(self.path)
            path = url.path
            if path in ("/", ""):
                self._send((core.WEB / "index.html").read_bytes(), TYPES[".html"], CSP)
            elif path in ("/favicon.ico", "/favicon.svg"):
                self._send((core.WEB / ("img/elobot.ico" if path.endswith("ico") else "img/favicon.svg")).read_bytes(), TYPES[Path(path).suffix])
            elif path == "/elobot/preview":
                self._send((core.WEB / "preview.html").read_bytes(), TYPES[".html"], PREVIEW_CSP)
            elif path == "/elobot/api/key":            # la page ouverte sur ce PC n'a pas à demander la clé
                if not self._refused(manage=True, key=False):
                    self._json(200, {"key": core.access_key()})
            elif path.startswith("/elobot/api/"):
                if not self._refused(manage=path[12:].strip("/") in ("access", "tools", "check")):
                    self._elobot(lambda: _get(svc, path[12:].strip("/"), parse_qs(url.query, keep_blank_values=True)))
            elif path.startswith("/elobot/"):
                got = _file(path[8:])
                if got is None:
                    self._json(404, {"error": {"message": "Fichier introuvable."}})
                else:
                    self._send(*got, cache="max-age=604800" if "/vendor/" in path or path.endswith(".woff2") else "no-cache")
            else:
                if path.rstrip("/") == "/moteur":      # la page d'origine du moteur, avec ses vues techniques
                    self.path = "/"
                super().do_GET()

        def do_POST(self):
            path = urlsplit(self.path).path
            if not path.startswith("/elobot/api/"):
                super().do_POST()
                return
            path = path[12:].strip("/")
            if not (self.headers.get("Content-Type") or "").startswith("application/json"):
                self.close_connection = True
                self._json(415, {"error": {"message": "Envoie du JSON."}})
                return
            if self._refused(manage=not path.startswith("chats/")):
                return
            try:
                raw = self._body()
            except server.BadBody as e:
                self._json(e.status, {"error": {"message": str(e)}})
                return

            def work():
                body = json.loads(raw or b"{}")
                if not isinstance(body, dict):
                    raise ValueError("un objet JSON est attendu")
                return _post(svc, path, body)
            self._elobot(work)

    return Handler


def main() -> int:
    if ENGINE_ID == "antchonk":                       # EloBot les choisit pour ce PC à l'installation ; changés depuis la page, ils n'auraient pas l'effet dit
        runconfig.EDITABLE = [e for e in runconfig.EDITABLE if e[0] not in ("mtp", "vram_reserve_mib")]
    server.make_handler, server.hub_from_config = make_handler, hub_from_config
    if _fatal:
        server.StrataEngine._raise_if_fatal_gpu = raise_if_fatal_gpu
    catalog.repair_paused_configs()
    if sys.stdout.isatty():
        from elobot import logo
        logo.print_banner(f"Serveur sur {core.base_url()}  ·  Ctrl+C pour arrêter")
    args = sys.argv[1:]
    if ENGINE_ID == "strata":                          # par sa commande `serve`, qui vérifie et répare ses réglages avant de lancer le même serveur
        from strata_cli.cli import main as strata_main
        return strata_main(["serve", *args])
    return server.main(args)


if __name__ == "__main__":
    sys.exit(main())
